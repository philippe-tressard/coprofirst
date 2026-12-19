#!/usr/bin/env python3
"""Garde-fou : chaque version distribuée d'une app est déclarée, et chaque contrat
figé est la référence de son plancher (#2919, #2970).

## Pourquoi

L'iOS 1.1 est sortie le 18/11/2026 sans entrée dans `EN_CIRCULATION` : neuf PR ont
touché le contrat, jugées contre la seule 1.0. La déclaration reposait sur une
mémoire — rien ne la demandait. Ce contrôle la demande : il lit les étiquettes
`vX.Y.Z` des dépôts des apps (`circulation.APPS`, dépôts publics) et refuse celle
qui n'a pas d'entrée. Il relit aussi chaque contrat figé contre la référence de
l'étiquette du serveur qu'il nomme : un contrat figé recopié d'un autre plancher
jugerait l'app contre ce qu'elle n'a pas compilé.

Les GREFFES au-dessus du plancher (#3722, `app/contrat/greffe.py`) se relisent aussi :
chaque fichier `<app>-<version>.au-dessus.json` doit être ce que `greffe.extraire` tire
de la release `au_dessus` (sa référence, et l'`openapi.json` joint à la release, qui
seul nomme les schémas), sans refus ; et la greffe déclarée doit être celle du dépôt de
l'app à l'étiquette — pour l'Android, `AU_DESSUS`, `GREFFES` et `CHAMPS` de
`contrat/plancher.env` (`PLANCHER` aussi). Une greffe oubliée dans la déclaration ne
serait protégée par rien.

🔴 Un dépôt illisible ou une étiquette du serveur introuvable rend **INCONNU** et
sort en **2** — jamais OK (`standards/04` §1).

Usage (depuis `api/`, dans la CI : job « Tests Python ») :
    python scripts/check_versions_en_circulation.py
    0 = conforme · 1 = écart · 2 = INCONNU
    python scripts/check_versions_en_circulation.py --figer-greffes
    écrit le fichier figé des greffes de chaque version qui en déclare
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.contrat import circulation as circ  # noqa: E402
from app.contrat import greffe as gr  # noqa: E402

DEPOT_DES_APPS = "https://github.com/philippe-tressard/{app}.git"
REFERENCE = "api/app/contrat/reference.json"
#: L'`openapi.json` joint à chaque release du serveur (`scripts/ci/lib-contrat-version.sh`).
OPENAPI_DE_LA_RELEASE = (
    "https://github.com/philippe-tressard/coprofirst/releases/download/{etiquette}/openapi.json"
)
#: Le fichier où l'app Android déclare son plancher et sa greffe, lu à l'étiquette.
PLANCHER_ANDROID = (
    "https://raw.githubusercontent.com/philippe-tressard/coprofirst-android/{etiquette}/"
    "contrat/plancher.env"
)


class Inconnu(Exception):
    pass


def _git(*args: str) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise Inconnu(f"git {' '.join(args)} : {r.stderr.strip() or r.returncode}")
    return r.stdout


def etiquettes(app: str) -> list[str]:
    sortie = _git("ls-remote", "--tags", "--refs", DEPOT_DES_APPS.format(app=app))
    return [
        ligne.split("refs/tags/", 1)[1] for ligne in sortie.splitlines() if "refs/tags/" in ligne
    ]


def reference_au_plancher(plancher: str) -> dict:
    """La référence du serveur à l'étiquette `plancher` — récupérée si le clone ne l'a pas
    (la CI clone sans étiquettes)."""
    try:
        _git("cat-file", "-e", f"{plancher}^{{commit}}")
    except Inconnu:
        _git(
            "fetch",
            "--quiet",
            "--depth=1",
            "--no-tags",
            "origin",
            f"refs/tags/{plancher}:refs/tags/{plancher}",
        )
    return json.loads(_git("show", f"{plancher}:{REFERENCE}"))


def _lire(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 — adresse fixe, https
            return r.read().decode("utf-8")
    except OSError as e:
        raise Inconnu(f"{url} : {e}") from e


def greffes_figees_attendues(v: circ.VersionPubliee) -> tuple[list[dict], list[str]]:
    plancher = circ.contrat_fige(v)["operations"]
    figees, refus = [], []
    for g in v.greffes:
        reference = reference_au_plancher(g.au_dessus)["operations"]
        openapi = json.loads(_lire(OPENAPI_DE_LA_RELEASE.format(etiquette=g.au_dessus)))
        fige, r = gr.extraire(g, plancher, reference, openapi)
        figees.append(fige)
        refus += [f"{v.nom} : greffe {g.au_dessus}, {m}" for m in r]
    return figees, refus


def greffes_fausses() -> list[str]:
    ecarts = []
    for v in circ.EN_CIRCULATION:
        if not v.greffes:
            continue
        attendues, refus = greffes_figees_attendues(v)
        ecarts += refus
        if not refus and circ.greffes_figees(v) != attendues:
            ecarts.append(
                f"{v.nom} : {v.fichier_greffes.name} n'est pas la greffe tirée de sa release — "
                "python scripts/check_versions_en_circulation.py --figer-greffes"
            )
    return ecarts


def greffes_hors_depot() -> list[str]:
    return [
        e
        for v in circ.EN_CIRCULATION
        if v.app == "coprofirst-android"
        for e in gr.ecarts_au_depot(
            v.nom,
            v.etiquette,
            v.plancher,
            v.greffes,
            gr.lire_plancher_env(_lire(PLANCHER_ANDROID.format(etiquette=v.etiquette))),
        )
    ]


def figer_greffes() -> int:
    for v in circ.EN_CIRCULATION:
        if not v.greffes:
            continue
        figees, refus = greffes_figees_attendues(v)
        if refus:
            print("\n".join(f"ÉCART — {m}" for m in refus))
            return 1
        texte = json.dumps({"greffes": figees}, ensure_ascii=False, indent=1, sort_keys=True)
        v.fichier_greffes.write_text(texte + "\n", encoding="utf-8")
        print(f"figé — {v.fichier_greffes.name}")
    return 0


def planchers_faux() -> list[str]:
    return [
        f"{v.nom} : le contrat figé n'est pas la référence de {v.plancher} ({v.fichier.name})"
        for v in circ.EN_CIRCULATION
        if circ.contrat_fige(v) != reference_au_plancher(v.plancher)
    ]


def main() -> int:
    try:
        if sys.argv[1:] == ["--figer-greffes"]:
            return figer_greffes()
        lues = {app: etiquettes(app) for app in circ.APPS}
        ecarts = (
            circ.etiquettes_non_declarees(lues)
            + planchers_faux()
            + greffes_fausses()
            + greffes_hors_depot()
        )
    except (Inconnu, subprocess.TimeoutExpired, OSError, ValueError) as e:
        print(f"INCONNU — {e}")
        return 2
    for e in ecarts:
        print(f"ÉCART — {e}")
    if ecarts:
        return 1
    print(
        f"OK — {len(circ.EN_CIRCULATION)} version(s) en circulation, étiquettes, planchers "
        "et greffes concordants"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

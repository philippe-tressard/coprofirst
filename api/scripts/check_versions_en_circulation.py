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

Les GREFFES au-dessus du plancher (#3722, #3748, `app/contrat/greffe.py`) se relisent
aussi : chaque fichier `<app>-<version>.au-dessus.json` doit être ce que la référence
de `au_dessus` en donne (`greffe.verifier`) — la référence seule, jamais l'`openapi.json`
de la release, que la purge retire (`purge-paquets.sh`) ; et la greffe déclarée doit
être celle du dépôt de l'app à l'étiquette :
- l'Android : les clés `CLES_PLANCHER_ENV` de `contrat/plancher.env` ; une clé que
  `depots_des_apps` ne connaît pas est un écart (#4310) ;
- l'iOS : `VERSION` de `scripts/generateurs/_plancher.py` et les routes des portes de
  `AU_DESSUS_DU_PLANCHER`, les routes et les schémas que `ROUTES_COMPLETEES` et
  `SCHEMAS_COMPLETES` complètent, les méthodes de `METHODES_AJOUTEES` (`contrat.py`), lus par
  l'arbre syntaxique ; ce qu'elle lit ou envoie hors du client ne se lit nulle part
  (`depots_des_apps.LIMITE_IOS`).
Une greffe oubliée dans la déclaration ne serait protégée par rien.

Les routes dépréciées qu'une version ne compile pas (`ECARTEES` des mêmes fichiers, #3271,
`app/contrat/ecartees.py`) se confrontent de même au dépôt de l'app, dans les deux sens : une
route écartée à tort se retirerait sous une app qui l'emploie.

Une version peut se déclarer AVANT son étiquette (#4008, `app/contrat/annonces.py`) : ses
sources se lisent alors au commit annoncé, et la sortie dit « déclarée, pas encore
étiquetée ».

🔴 Un dépôt ou un commit illisible, une étiquette du serveur introuvable rendent
**INCONNU** et sortent en **2** — jamais OK (`standards/04` §1). Les écarts déjà trouvés
s'écrivent quand même. Une panne de GitHub se réessaie d'abord (`scripts/ci/reessai.py`, #4064),
et les fichiers des apps ont une seconde voie (`SourcesDeLApp`, #4118).

Usage (depuis `api/`, dans la CI : job « Tests Python ») :
    python scripts/check_versions_en_circulation.py
    0 = conforme · 1 = écart · 2 = INCONNU
    python scripts/check_versions_en_circulation.py --figer-greffes
    écrit le fichier figé des greffes de chaque version qui en déclare : un figé conforme
    se garde, l'`openapi.json` de la release n'est lu que pour `Greffe.lues_a_la_release`
"""

from __future__ import annotations

import http.client
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "api"), str(RACINE / "scripts" / "ci")]

from app.contrat import annonces as an  # noqa: E402
from app.contrat import circulation as circ  # noqa: E402
from app.contrat import depots_des_apps as da  # noqa: E402
from app.contrat import ecartees as ec  # noqa: E402
from app.contrat import greffe as gr  # noqa: E402
from app.utils import horloge  # noqa: E402
from app.utils.dates_fr import date_courte  # noqa: E402
from reessai import ESSAIS, avec_reessais, est_une_panne  # noqa: E402

DEPOT_DES_APPS = "https://github.com/philippe-tressard/{app}.git"
REFERENCE = "api/app/contrat/reference.json"
#: L'`openapi.json` joint à chaque release du serveur (`scripts/ci/lib-contrat-version.sh`).
OPENAPI_DE_LA_RELEASE = (
    "https://github.com/philippe-tressard/coprofirst/releases/download/{etiquette}/openapi.json"
)
#: Un fichier du dépôt d'une app, où elle déclare plancher et greffes — lu à l'étiquette, ou
#: au commit annoncé tant qu'elle n'est pas posée. La voie de repli de `SourcesDeLApp`.
SOURCE_DE_L_APP = "https://raw.githubusercontent.com/philippe-tressard/{app}/{revision}/{chemin}"


#: Un fichier plus lourd ne se rapatrie pas : ceux qu'on lit pèsent quelques dizaines de Ko.
POIDS_LU = "blob:limit=1m"
#: Ce que git écrit quand GitHub a RÉPONDU que l'étiquette ou le commit n'existe pas.
ABSENTS = ("couldn't find remote ref", "not our ref")


class Inconnu(Exception):
    pass


class Panne(Inconnu):
    """GitHub n'a pas répondu : une autre voie peut le dire. Une réponse n'en est pas une."""


#: Ce qui empêche de juger : un INCONNU, jamais un OK.
ILLISIBLE = (Inconnu, subprocess.TimeoutExpired, OSError, ValueError)


def _git(*args: str) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise Inconnu(f"git {' '.join(args)} : {r.stderr.strip() or r.returncode}")
    return r.stdout


def _git_distant(*args: str) -> str:
    """Un git qui lit GitHub. Une étiquette absente est une réponse : elle ne se réessaie pas."""

    def panne(e: Exception) -> bool:
        return not any(absent in str(e) for absent in ABSENTS)

    try:
        return avec_reessais(lambda: _git(*args), panne=panne)
    except (Inconnu, subprocess.TimeoutExpired) as e:
        raise (Panne if panne(e) else Inconnu)(f"GitHub, par {e}") from e


def etiquettes(app: str) -> dict[str, str]:
    """{étiquette: commit}. Une étiquette annotée a deux lignes, la seconde (`^{}`) dit le
    commit : elle suit la première, et la remplace."""
    commits = {}
    for ligne in _git_distant("ls-remote", "--tags", DEPOT_DES_APPS.format(app=app)).splitlines():
        if "\trefs/tags/" in ligne:
            commit, nom = ligne.split("\trefs/tags/", 1)
            commits[nom.removesuffix("^{}")] = commit
    return commits


def reference_au_plancher(plancher: str) -> dict:
    """La référence du serveur à l'étiquette `plancher` — récupérée si le clone ne l'a pas
    (la CI clone sans étiquettes)."""
    try:
        _git("cat-file", "-e", f"{plancher}^{{commit}}")
    except Inconnu:
        _git_distant(
            "fetch",
            "--quiet",
            "--depth=1",
            "--no-tags",
            "origin",
            f"refs/tags/{plancher}:refs/tags/{plancher}",
        )
    return json.loads(_git("show", f"{plancher}:{REFERENCE}"))


def _lire(url: str) -> str:
    def lire() -> str:
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 — adresse fixe, https
            return r.read().decode("utf-8")

    try:
        return avec_reessais(lire)
    except (OSError, http.client.HTTPException) as e:
        muet = f"GitHub en panne après {ESSAIS} essais, " if est_une_panne(e) else ""
        raise Inconnu(f"{muet}{url} : {e}") from e


def _openapi(g) -> dict:
    return json.loads(_lire(OPENAPI_DE_LA_RELEASE.format(etiquette=g.au_dessus)))


def greffes_fausses() -> list[str]:
    ecarts = []
    for v in circ.EN_CIRCULATION:
        if not v.greffes:
            continue
        plancher = circ.contrat_fige(v)["operations"]
        figees = circ.greffes_figees(v)
        if len(figees) != len(v.greffes):
            ecarts.append(f"{v.nom} : {v.fichier_greffes.name} ne porte pas chaque greffe déclarée")
            continue
        for i, (g, fige) in enumerate(zip(v.greffes, figees, strict=True)):
            reference = reference_au_plancher(g.au_dessus)["operations"]
            socle = gr.promis(plancher, figees[:i])
            ecarts += [
                f"{v.nom} : greffe {g.au_dessus}, {m} — python scripts/"
                "check_versions_en_circulation.py --figer-greffes"
                for m in gr.verifier(g, fige, socle, reference)
            ]
    return ecarts


class SourcesDeLApp:
    """Les fichiers d'une app à ses étiquettes ou à ses commits annoncés, par deux voies (#4118).

    1. Un seul `git fetch` les rapatrie tous, dans un dépôt jetable : github.com, dont
       `etiquettes` dépend déjà.
    2. Git en panne : raw.githubusercontent.com, un fichier à la fois.

    `raw` était seul, seize lectures par exécution : ses 503 ont rougi trois PR le 26/12/2026,
    malgré les essais. Seule une PANNE mène au repli : une étiquette, un commit ou un fichier
    absent est une réponse, qui ne se cherche pas ailleurs jusqu'au vert.
    """

    def __init__(self, app: str, revisions: list[str], depot: Path) -> None:
        self.app, self.git_dir, self.panne = app, f"--git-dir={depot}", None
        _git("init", "--quiet", "--bare", str(depot))
        voulues = [
            r if re.fullmatch("[0-9a-f]{40}", r) else f"refs/tags/{r}:refs/tags/{r}"
            for r in dict.fromkeys(revisions)
        ]
        options = ("--quiet", "--no-tags", "--depth=1", f"--filter={POIDS_LU}")
        try:
            _git_distant(self.git_dir, "fetch", *options, DEPOT_DES_APPS.format(app=app), *voulues)
        except Panne as e:
            self.panne = e

    def lire(self, revision: str, chemin: str) -> str:
        if self.panne is None:
            return _git(self.git_dir, "show", f"{revision}:{chemin}")
        try:
            return _lire(SOURCE_DE_L_APP.format(app=self.app, revision=revision, chemin=chemin))
        except Inconnu as e:
            raise Inconnu(f"{self.panne} — puis {e}") from e


def greffes_hors_depot(attendues: tuple[an.Annonce, ...] = ()) -> list[str]:
    """`attendues` : les annonces sans étiquette, lues à leur commit."""
    commits = {a.cle: a.commit for a in attendues}
    par_app: dict[str, list[tuple[circ.VersionPubliee, str]]] = {}
    for v in circ.EN_CIRCULATION:
        revision = commits.get((v.app, v.etiquette), v.etiquette)
        par_app.setdefault(v.app, []).append((v, revision))
    ecarts = []
    with tempfile.TemporaryDirectory() as dossier:
        for app, versions in par_app.items():
            sources = SourcesDeLApp(app, [r for _, r in versions], Path(dossier) / app)
            for v, revision in versions:
                ecarts += _greffes_au_depot(v, revision, sources)
    return ecarts


def _greffes_au_depot(v: circ.VersionPubliee, revision: str, sources: SourcesDeLApp) -> list[str]:
    if v.app == "coprofirst-android":
        texte = sources.lire(revision, "contrat/plancher.env")
        valeurs = da.lire_plancher_env(texte)
        lues = tuple(valeurs.get(ec.CLE, "").split())
        return (
            da.cles_inconnues(v.nom, revision, texte)
            + da.ecarts_au_depot(v.nom, revision, v.plancher, v.greffes, valeurs)
            + ec.ecarts_au_depot(v.nom, revision, v.ecartees, lues)
        )
    if v.app == "coprofirst-ios":
        plancher_py = sources.lire(revision, "scripts/generateurs/_plancher.py")
        contrat_py = sources.lire(revision, "scripts/generateurs/contrat.py")
        plancher_lu, portes = da.lire_depot_ios(plancher_py, contrat_py)
        completees = da.lire_routes_completees(contrat_py)
        return (
            da.ecarts_au_depot_ios(v.nom, v.plancher, v.greffes, plancher_lu, portes)
            + da.routes_completees_oubliees(v.nom, v.greffes, completees)
            + da.ecarts_des_methodes(v.nom, v.greffes, da.lire_methodes_ajoutees(contrat_py))
            + da.schemas_completes_oublies(v.nom, v.greffes, contrat_py)
            + ec.ecarts_au_depot(v.nom, revision, v.ecartees, ec.lire_ios(plancher_py))
        )
    return []


def figer_greffes() -> int:
    for v in circ.EN_CIRCULATION:
        if not v.greffes:
            continue
        plancher = circ.contrat_fige(v)["operations"]
        existants = circ.greffes_figees(v) if v.fichier_greffes.exists() else []
        figees, refus = [], []
        for g in v.greffes:
            reference = reference_au_plancher(g.au_dessus)["operations"]
            socle = gr.promis(plancher, figees)
            fige, r = gr.refiger(g, existants, socle, reference, lambda g=g: _openapi(g))
            figees.append(fige)
            refus += [f"{v.nom} : greffe {g.au_dessus}, {m}" for m in r]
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


def etiquettes_et_annonces(lues: dict[str, dict[str, str]]) -> list[str]:
    """Une version en attente ne se réclame pas ; tout le reste se juge comme avant."""
    attendues = {a.cle for a in an.en_attente(lues, an.ANNONCEES)}
    declarees = {(v.app, v.etiquette) for v in circ.EN_CIRCULATION}
    reclamees = tuple(v for v in circ.EN_CIRCULATION if (v.app, v.etiquette) not in attendues)
    aujourd_hui = horloge.aujourd_hui()
    return (
        circ.etiquettes_non_declarees({app: list(e) for app, e in lues.items()}, reclamees)
        + an.mal_ecrites(an.ANNONCEES, declarees, aujourd_hui)
        + an.ecarts(lues, an.ANNONCEES, aujourd_hui)
    )


def main() -> int:
    if sys.argv[1:] == ["--figer-greffes"]:
        try:
            return figer_greffes()
        except ILLISIBLE as e:
            print(f"INCONNU — {e}")
            return 2
    trouves, inconnu = 0, None
    attendues: tuple[an.Annonce, ...] = ()
    try:
        lues = {app: etiquettes(app) for app in circ.APPS}
        attendues = an.en_attente(lues, an.ANNONCEES)
        for juger in (
            lambda: etiquettes_et_annonces(lues),
            planchers_faux,
            greffes_fausses,
            circ.ecartees_fausses,
            lambda: greffes_hors_depot(attendues),
        ):
            for e in juger():
                trouves += 1
                print(f"ÉCART — {e}")
    except ILLISIBLE as e:
        inconnu = e
    for a in attendues:
        echeance = f"le {date_courte(a.echeance)}" if a.echeance else "INCONNUE"
        print(
            f"ANNONCÉE — {a} : déclarée, pas encore étiquetée "
            f"(commit {a.commit[:7]}, échéance {echeance})"
        )
    if inconnu is not None:
        print(f"INCONNU — {inconnu}")
        return 2
    if trouves:
        return 1
    en_attente = f", dont {len(attendues)} déclarée, pas encore étiquetée" if attendues else ""
    print(
        f"OK — {len(circ.EN_CIRCULATION)} version(s) en circulation{en_attente} : étiquettes, "
        "planchers, greffes et routes écartées concordants"
    )
    print(f"LIMITE — iOS : {da.LIMITE_IOS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

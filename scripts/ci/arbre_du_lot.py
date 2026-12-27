#!/usr/bin/env python3
"""L'arbre d'une MEP est celui de son dernier lot, à la version près (#4215).

POURQUOI — `conduire-mep.sh` pose la version sur `dev` par un commit qui ne touche que
trois champs, puis ouvre la PR `dev → main`. L'arbre change donc, `arbre_deja_vert.py`
n'y reconnaît plus rien, et la suite entière que le lot venait de passer se rejouait :
cinq tranches de navigateur et cinq de pytest, le chemin le plus long d'une MEP.

CE QUI EST PROUVÉ — l'arbre jugé `X` est celui du commit `V`, tête de `dev`. `V` n'a qu'un
parent `P`, et de `P` à `V` deux fichiers seulement diffèrent, `front/package.json` et
`front/package-lock.json`, par la seule valeur des trois champs de version. L'arbre `T` de
`P` est alors l'arbre DU LOT, et une exécution qui l'a jugé vaut pour ce qui ne lit pas la
version — à la règle inchangée d'`arbre_deja_vert.juger`.

CE QUI NE SAUTE PAS — ce qui lit la version, et ce que le lot n'a pas joué : les contrôles
Python, le build, les scripts, la suite « deux ans plus tard » (elle ne joue pas sur une PR
vers `dev`, #3454 ; elle rejoue ici tout le bureau avec la vraie version) et les tests
marqués `lit_la_version`.

DANS LE DOUTE, TOUT JOUE — un fichier de plus, un mode changé, une version illisible, un
arbre tronqué, une preuve de plus de `AGE_MAX_S` : `non`.

    arbre_du_lot.py chercher            # ARBRE, GITHUB_* ; écrit `<preuve>=oui|non`
    arbre_du_lot.py rejouer [--push] <PR> […]    # au poste : ce qu'il aurait dit d'une MEP passée
    arbre_du_lot.py --selftest
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import urllib.error

from arbre_deja_vert import (
    _SHA,
    JOBS_REQUIS,
    _arbre_du_commit,
    _lire,
    _lire_liste,
    _secondes,
    prouver,
)

PAQUET, VERROU = "front/package.json", "front/package-lock.json"
VERSIONNES = frozenset({PAQUET, VERROU})
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
#: Une suite verte trois jours plus tôt ne dit plus rien des tests qui lisent l'heure.
AGE_MAX_S = 3 * 86400
AVANCEE = "deux ans plus tard"

#: Chaque preuve : le job dont la marque l'indexe, et la règle qui la juge.
PREUVES: dict[str, tuple[str, dict[str, str]]] = {
    "e2e-ordinaire": ("e2e-frontend", {**JOBS_REQUIS["e2e-frontend"], "sauf": AVANCEE}),
    "suite-pytest": ("test-backend", JOBS_REQUIS["test-backend"]),
}
#: Ce que la PR `dev → main` a joué elle-même : relu au push de `main`, sur l'arbre exact.
E2E_AVANCEE = {**JOBS_REQUIS["e2e-frontend"], "seules": AVANCEE}


# ── Règles pures ────────────────────────────────────────────────────────────────


def sans_version(chemin: str, texte: str) -> tuple[str, str] | None:
    """(contenu sans sa version, version), ou None si elle ne se lit pas exactement. PURE.

    Les champs se retirent de l'OBJET, pas du texte : une dépendance au même numéro garde
    le sien. Le reste du texte est comparé par ses lignes, ordre et espaces compris."""
    try:
        objet = json.loads(texte)
        lues = [objet["version"]]
        if chemin == VERROU:
            lues.append(objet["packages"][""]["version"])
    except (ValueError, KeyError, TypeError):
        return None
    if len(set(lues)) != 1 or not isinstance(lues[0], str) or not _SEMVER.match(lues[0]):
        return None
    ligne = re.compile(r'^(\s*"version": )"' + re.escape(lues[0]) + r'"(,?)$', re.MULTILINE)
    #  Les champs du projet sont les PREMIERS du fichier : npm les écrit en tête.
    neutre, faites = ligne.subn(r'\1"—"\2', texte, count=len(lues))
    if faites != len(lues):
        return None
    try:
        relu = json.loads(neutre)
    except ValueError:
        return None
    objet["version"] = "—"
    if chemin == VERROU:
        objet["packages"][""]["version"] = "—"
    return (neutre, lues[0]) if relu == objet else None


def ecart_de_version(avant: dict, apres: dict, lire_blob) -> str | None:
    """Le motif pour lequel deux arbres diffèrent d'AUTRE CHOSE que la version, ou None.

    `avant`, `apres` : {chemin: (mode, sha)}. PURE, `lire_blob` lui étant passé."""
    differents = {c for c in avant.keys() | apres.keys() if avant.get(c) != apres.get(c)}
    if differents != VERSIONNES:
        autres = sorted(differents ^ VERSIONNES)
        return f"diffère d'autre chose que des deux fichiers de version : {', '.join(autres[:3])}"
    posees = set()
    for chemin in sorted(VERSIONNES):
        if chemin not in avant or chemin not in apres:
            return f"{chemin} ajouté ou retiré"
        if avant[chemin][0] != apres[chemin][0]:
            return f"{chemin} : mode changé"
        a, b = (sans_version(chemin, lire_blob(x[chemin][1])) for x in (avant, apres))
        if a is None or b is None:
            return f"{chemin} : version illisible"
        if a[0] != b[0]:
            return f"{chemin} : un autre champ que la version a changé"
        posees.add(b[1])
    return None if len(posees) == 1 else "les deux fichiers ne portent pas la même version"


# ── Entrées et sorties ──────────────────────────────────────────────────────────


def _fichiers(depot: str, arbre: str, jeton: str) -> dict[str, tuple[str, str]]:
    lu = _lire(f"/repos/{depot}/git/trees/{arbre}?recursive=1", jeton)
    if lu.get("truncated") is not False:
        raise ValueError(f"arbre {arbre[:9]} tronqué")
    return {e["path"]: (e["mode"], e["sha"]) for e in lu["tree"] if e["type"] != "tree"}


def _tete(depot: str, evenement: dict, jeton: str) -> tuple[str | None, str]:
    """Le commit `V` : la tête de la PR vers `main`, ou de celle que ce push a fusionnée."""
    if pr := evenement.get("pull_request"):
        if pr["base"]["ref"] != "main":
            return None, "PR qui ne vise pas main"
        return pr["head"]["sha"], ""
    if evenement.get("ref") != "refs/heads/main" or not _SHA.match(evenement.get("after") or ""):
        return None, "ni PR vers main ni push de main"
    commit = evenement["after"]
    prs = [
        p
        for p in _lire_liste(f"/repos/{depot}/commits/{commit}/pulls?per_page=100", jeton)
        if p["base"]["ref"] == "main" and p.get("merge_commit_sha") == commit
    ]
    if len(prs) != 1:
        return None, f"{len(prs)} PR fusionnée(s) par ce commit"
    return prs[0]["head"]["sha"], ""


def arbre_du_lot(depot: str, tete: str, arbre: str, jeton: str) -> tuple[str | None, str]:
    """(l'arbre du lot, ce qui a été constaté). Sans commit de version : l'arbre lui-même."""
    if _arbre_du_commit(depot, tete, jeton) != arbre:
        return None, f"la tête {tete[:9]} n'a pas l'arbre jugé (main a bougé)"
    parents = _lire(f"/repos/{depot}/git/commits/{tete}", jeton)["parents"]
    if len(parents) != 1:
        return arbre, "la tête est une fusion : arbre jugé tel quel"
    dessous = _arbre_du_commit(depot, parents[0]["sha"], jeton)
    if dessous is None:
        return None, "arbre du parent illisible"

    def lire_blob(sha: str) -> str:
        return base64.b64decode(_lire(f"/repos/{depot}/git/blobs/{sha}", jeton)["content"]).decode()

    motif = ecart_de_version(
        _fichiers(depot, dessous, jeton), _fichiers(depot, arbre, jeton), lire_blob
    )
    if motif:
        return arbre, f"pas un commit de version ({motif}) : arbre jugé tel quel"
    return dessous, f"version seule depuis {parents[0]['sha'][:9]}"


def _assez_recente(depot: str, execution: int, jeton: str, maintenant: float) -> bool:
    cree = _secondes(
        _lire(f"/repos/{depot}/actions/runs/{execution}", jeton).get("created_at", "")
    )
    return cree is not None and maintenant - cree <= AGE_MAX_S


def juger_la_mep(depot, depot_id, evenement, arbre, jeton, maintenant) -> dict[str, tuple]:
    """{preuve: (exécution ou None, constat)}."""
    tete, refus = _tete(depot, evenement, jeton)
    lot, constat = (None, refus) if tete is None else arbre_du_lot(depot, tete, arbre, jeton)
    rendu: dict[str, tuple] = {}
    for preuve, (marque, regle) in PREUVES.items():
        execution, dit = (None, constat)
        if lot is not None:
            execution, dit = prouver(marque, lot, depot, depot_id, jeton, regle)
            dit = f"{constat} ; {dit}"
        if execution and not _assez_recente(depot, execution, jeton, maintenant):
            execution, dit = None, f"{dit} — trop ancienne (plus de {AGE_MAX_S // 3600} h)"
        rendu[preuve] = (execution, dit)
    #  Au push de `main` : la suite avancée jouée par la PR, plus les tranches du lot.
    rendu["e2e-frontend"] = (None, "se relit au push de main seulement")
    if not evenement.get("pull_request") and rendu["e2e-ordinaire"][0]:
        rendu["e2e-frontend"] = prouver("e2e-frontend", arbre, depot, depot_id, jeton, E2E_AVANCEE)
    return rendu


def chercher() -> int:
    env = os.environ
    rendu = {p: (None, "contexte illisible") for p in (*PREUVES, "e2e-frontend")}
    try:
        with open(env["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
            evenement = json.load(f)
        rendu = juger_la_mep(
            env["GITHUB_REPOSITORY"],
            int(env["GITHUB_REPOSITORY_ID"]),
            evenement,
            env.get("ARBRE", ""),
            env["GITHUB_TOKEN"],
            time.time(),
        )
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as e:
        rendu = {p: (None, f"illisible ({e}) : tout joue") for p in rendu}
    lignes = ["### L'arbre du lot, à la version près", "", "| Preuve | Verdict |", "|---|---|"]
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        for preuve, (execution, constat) in rendu.items():
            verdict = "✓ déjà jouée" if execution else "joue"
            print(f"{preuve} : {verdict} — {constat}")
            lignes.append(f"| `{preuve}` | {verdict} — {constat} |")
            f.write(f"{preuve}={'oui' if execution else 'non'}\n")
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
    return 0


def rejouer(numeros: list[str]) -> int:
    """Au poste, en LECTURE : ce que ce juge aurait dit des PR `dev → main` nommées, ou du
    push de `main` qui a fusionné chacune (`--push` en tête)."""
    pousse = numeros[0] == "--push"
    numeros = numeros[1:] if pousse else numeros
    depot, jeton = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    depot_id = _lire(f"/repos/{depot}", jeton)["id"]
    for numero in numeros:
        pr = _lire(f"/repos/{depot}/pulls/{numero}", jeton)
        arbre = _arbre_du_commit(depot, pr["head"]["sha"], jeton) or ""
        instant = _secondes(pr["created_at"])
        evenement: dict = {"pull_request": pr}
        if pousse:  #  Le push de `main` qui l'a fusionnée, plutôt que la PR.
            evenement = {"ref": "refs/heads/main", "after": pr["merge_commit_sha"]}
        rendu = juger_la_mep(depot, depot_id, evenement, arbre, jeton, instant)
        dit = " | ".join(
            f"{p} {'oui' if e else 'non'} ({e or c})"
            for p, (e, c) in rendu.items()
            if pousse or p in PREUVES
        )
        print(f"PR {numero} : {dit}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        from arbre_du_lot_selftest import lancer

        sys.exit(lancer())
    if sys.argv[1:] == ["chercher"]:
        sys.exit(chercher())
    if sys.argv[1:2] == ["rejouer"] and sys.argv[2:]:
        sys.exit(rejouer(sys.argv[2:]))
    print(__doc__)
    sys.exit(2)

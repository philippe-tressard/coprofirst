#!/usr/bin/env python3
"""Le mécanisme de l'arbre déjà jugé saute bien des jobs (#3464).

POURQUOI — `arbre_deja_vert.py` (#2632) promettait qu'un arbre jugé vert ne se
rejoue pas. Relevé le 13/12/2026 : 0 job sauté sur 531, en un mois de pushs sur
`main`. Le juge refusait — dans le bon sens, jamais un faux vert —, mais le
mécanisme d'économie n'économisait rien, et aucun contrôle ne le disait :
`test_ci_arbre_deja_vert.py` tient le câblage, pas l'effet.

CE QUI SE MESURE — les N dernières exécutions VERTES de `ci.yml` sur un push de
`main` (chacune porte l'arbre que la PR `dev → main` vient de juger) : au moins un
job requis y a conclu `skipped`. Zéro sur N : le mécanisme ne saute plus rien, code 1.
API illisible ou moins de N exécutions : INCONNU, code 2 — jamais un vert.

Et de même (#4215) les tranches de navigateur que le lot a déjà jouées, sur les
`N_MEP` dernières PR `dev → main` : aucune sautée, l'économie de `arbre_du_lot.py` a disparu.

Lancé chaque semaine par `plafonds-jobs.yml` ; un rouge y ouvre le ticket de
l'alerte d'échec. Son autotest est joué par la CI des PR.

    sauts_arbre.py              # GITHUB_TOKEN, GITHUB_REPOSITORY
    sauts_arbre.py --selftest
"""

from __future__ import annotations

import os
import sys
import urllib.error

from arbre_deja_vert import JOBS_REQUIS, _lire, _toutes_les_pages, _tranche_retenue
from arbre_du_lot import PREUVES

#: Combien d'exécutions de push sur `main` relire.
N = 5
NOMS = frozenset(r["nom"] for r in JOBS_REQUIS.values())
#: Un doute fait tout rejouer une fois sur quatre (relevé du 27/12/2026) : dix MEP suffisent.
N_MEP = 10
ORDINAIRE = PREUVES["e2e-ordinaire"][1]


def verdict(executions: list[list[dict]] | None, n: int = N) -> tuple[int, str]:
    """PURE. `executions` : les jobs de chaque exécution relue, ou None (API illisible)."""
    if executions is None:
        return 2, "INCONNU — l'historique des exécutions n'a pas pu être lu"
    if len(executions) < n:
        return 2, f"INCONNU — {len(executions)} exécution(s) de push sur main, {n} attendues"
    sautes = sum(
        1
        for jobs in executions
        for j in jobs
        if j.get("name") in NOMS and j.get("conclusion") == "skipped"
    )
    if sautes == 0:
        return 1, (
            f"aucun job requis sauté sur les {n} derniers pushs verts de main : l'arbre "
            "déjà jugé ne saute plus rien (#3464) — lire le job « Arbre déjà jugé ? »"
        )
    return 0, f"{sautes} job(s) requis sauté(s) sur les {n} derniers pushs verts de main"


def tranche_economisee(job: dict) -> bool:
    """PURE. Une tranche ordinaire verte dont les tests n'ont pas joué : le lot les avait joués."""
    etapes = [e for e in job.get("steps") or [] if e.get("name") == ORDINAIRE["etape_tranche"]]
    return (
        _tranche_retenue(job.get("name") or "", ORDINAIRE)
        and job.get("conclusion") == "success"
        and any(e.get("conclusion") == "skipped" for e in etapes)
    )


def verdict_mep(executions: list[list[dict]] | None, n: int = N_MEP) -> tuple[int, str]:
    """PURE. Comme `verdict`, sur les PR `dev → main`."""
    if executions is None:
        return 2, "INCONNU — l'historique des PR vers main n'a pas pu être lu"
    if len(executions) < n:
        return 2, f"INCONNU — {len(executions)} exécution(s) de PR vers main, {n} attendues"
    meps = sum(any(map(tranche_economisee, jobs)) for jobs in executions)
    if meps == 0:
        return 1, (
            f"aucune des {n} dernières MEP n'a sauté les tranches de son lot : l'arbre du lot "
            "ne prouve plus rien (#4215) — lire « L'arbre du lot, à la version près »"
        )
    return 0, f"{meps} MEP sur {n} n'ont pas rejoué les tranches de leur lot"


def lire(
    depot: str, jeton: str, n: int = N, filtre: str = "branch=main&event=push"
) -> list[list[dict]] | None:
    try:
        runs = _lire(
            f"/repos/{depot}/actions/workflows/ci.yml/runs?{filtre}&status=success&per_page={n}",
            jeton,
        ).get("workflow_runs", [])
        return [
            _toutes_les_pages(
                f"/repos/{depot}/actions/runs/{r['id']}/jobs?per_page=100", "jobs", jeton
            )
            for r in runs[:n]
        ]
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"? API illisible : {e}")
        return None


def autotest() -> int:
    saute = {"name": "Build SvelteKit", "conclusion": "skipped"}
    joue = {"name": "Build SvelteKit", "conclusion": "success"}
    hors_juge = {"name": "Arbre déjà jugé ?", "conclusion": "skipped"}
    pas = ORDINAIRE["etape_tranche"]
    ordinaire = {"name": "Tests de navigateur — Chromium 1/4", "conclusion": "success"}
    eco = {**ordinaire, "steps": [{"name": pas, "conclusion": "skipped"}]}
    jouee = {**ordinaire, "steps": [{"name": pas, "conclusion": "success"}]}
    avancee = {**eco, "name": "Tests de navigateur — Chromium, deux ans plus tard 1/4"}
    cas = [
        ("un saut sur cinq exécutions : vert", verdict([[saute]] + [[joue]] * 4)[0], 0),
        ("aucun saut : rouge", verdict([[joue]] * 5)[0], 1),
        ("un job hors du juge sauté ne compte pas", verdict([[hors_juge]] * 5)[0], 1),
        ("API illisible : inconnu", verdict(None)[0], 2),
        ("historique trop court : inconnu", verdict([[saute]] * 2)[0], 2),
        ("une MEP sur dix économisée : vert", verdict_mep([[eco]] + [[joue]] * 9)[0], 0),
        ("aucune MEP économisée : rouge", verdict_mep([[jouee, avancee]] * 10)[0], 1),
        ("MEP illisibles : inconnu", verdict_mep(None)[0], 2),
        ("trop peu de MEP : inconnu", verdict_mep([[eco]] * 3)[0], 2),
    ]
    echecs = [
        f"ÉCHEC — {nom} : {obtenu} (attendu {attendu})"
        for nom, obtenu, attendu in cas
        if obtenu != attendu
    ]
    for e in echecs:
        print(e)
    print(f"selftest sauts_arbre : {len(cas) - len(echecs)}/{len(cas)} OK")
    return 1 if echecs else 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--selftest"]:
        return autotest()
    depot, jeton = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", "")
    lisible = bool(depot and jeton)
    rendus = [
        verdict(lire(depot, jeton) if lisible else None),
        verdict_mep(
            lire(depot, jeton, N_MEP, "branch=dev&event=pull_request") if lisible else None
        ),
    ]
    for code, message in rendus:
        print(("::error::" if code else "✓ ") + message)
    return max(code for code, _ in rendus)


if __name__ == "__main__":
    sys.exit(main())

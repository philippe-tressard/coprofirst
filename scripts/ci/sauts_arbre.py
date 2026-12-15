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

Lancé chaque semaine par `plafonds-jobs.yml` ; un rouge y ouvre le ticket de
l'alerte d'échec. Son autotest est joué par la CI des PR.

    sauts_arbre.py              # GITHUB_TOKEN, GITHUB_REPOSITORY
    sauts_arbre.py --selftest
"""

from __future__ import annotations

import os
import sys
import urllib.error

from arbre_deja_vert import JOBS_REQUIS, _lire, _toutes_les_pages

#: Combien d'exécutions de push sur `main` relire.
N = 5
NOMS = frozenset(r["nom"] for r in JOBS_REQUIS.values())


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


def lire(depot: str, jeton: str, n: int = N) -> list[list[dict]] | None:
    try:
        runs = _lire(
            f"/repos/{depot}/actions/workflows/ci.yml/runs"
            f"?branch=main&event=push&status=success&per_page={n}",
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
    cas = [
        ("un saut sur cinq exécutions : vert", verdict([[saute]] + [[joue]] * 4)[0], 0),
        ("aucun saut : rouge", verdict([[joue]] * 5)[0], 1),
        ("un job hors du juge sauté ne compte pas", verdict([[hors_juge]] * 5)[0], 1),
        ("API illisible : inconnu", verdict(None)[0], 2),
        ("historique trop court : inconnu", verdict([[saute]] * 2)[0], 2),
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
    code, message = verdict(lire(depot, jeton) if depot and jeton else None)
    print(("::error::" if code else "✓ ") + message)
    return code


if __name__ == "__main__":
    sys.exit(main())

# SPDX-FileCopyrightText: 2026 Philippe Tressard
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aucune construction d'image ne dépose son « build record » en artefact (#3744).

POURQUOI (19/12/2026) — `docker/build-push-action` dépose à chaque image un artefact
`*.dockerbuild` que rien ne lit : il en restait 6 346 (372 Mo, gardés 90 jours).
`DOCKER_BUILD_RECORD_UPLOAD=false` l'arrête ; il est posé UNE fois, dans
`GITHUB_ENV`, par l'action locale `buildx-miroir`, que tout job qui construit appelle
déjà (`test_ci_sans_docker_hub.py` refuse buildx installé autrement).

CE QUE CE TEST TIENT :

- l'action `buildx-miroir` pose le réglage avant d'installer buildx ;
- dans chaque job, un `build-push-action` vient après l'appel de `buildx-miroir` —
  avant lui, `GITHUB_ENV` ne porte pas encore le réglage ;
- aucun workflow ni aucun pas ne le rétablit par son `env:`.

La décision est une fonction pure (`ecarts`), éprouvée sur un workflow fautif avant
d'être jouée sur le dépôt.
"""

from __future__ import annotations

from tests.aides_compose import RACINE, lire_yaml

WORKFLOWS = RACINE / ".github" / "workflows"
ACTION_BUILDX = RACINE / ".github" / "actions" / "buildx-miroir" / "action.yml"
APPEL_BUILDX = "./.github/actions/buildx-miroir"
REGLAGE = "DOCKER_BUILD_RECORD_UPLOAD"


def _retabli(porteur: dict) -> bool:
    valeur = (porteur.get("env") or {}).get(REGLAGE)
    return valeur is not None and str(valeur).lower() != "false"


def ecarts(nom: str, flux: dict) -> list[str]:
    """Les constructions d'un workflow lu par `lire_yaml` qui déposeraient leur
    enregistrement. PURE."""
    trouves = [f"{nom} — `{REGLAGE}` rétabli par l'`env:` du workflow"] if _retabli(flux) else []
    for nom_job, job in (flux.get("jobs") or {}).items():
        lieu = f"{nom}:{nom_job}"
        if _retabli(job):
            trouves.append(f"{lieu} — `{REGLAGE}` rétabli par l'`env:` du job")
        buildx_appele = False
        for pas in job.get("steps") or []:
            uses = pas.get("uses", "")
            if uses.startswith(APPEL_BUILDX):
                buildx_appele = True
            if _retabli(pas):
                trouves.append(f"{lieu} — `{REGLAGE}` rétabli par un pas")
            if uses.startswith("docker/build-push-action@") and not buildx_appele:
                trouves.append(f"{lieu} — `build-push-action` sans `{APPEL_BUILDX}` avant lui")
    return trouves


def test_la_decision_refuse_chaque_depot_d_enregistrement():
    construire = {"uses": "docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc"}
    fautif = {
        "env": {REGLAGE: "true"},
        "jobs": {
            "sans_action": {"steps": [construire]},
            "action_trop_tard": {"steps": [construire, {"uses": APPEL_BUILDX}]},
            "retabli": {"steps": [{"uses": APPEL_BUILDX}, {**construire, "env": {REGLAGE: 1}}]},
        },
    }
    trouves = ecarts("fautif.yml", fautif)
    assert len(trouves) == 4, trouves
    conforme = {"jobs": {"j": {"steps": [{"uses": APPEL_BUILDX}, construire]}}}
    assert ecarts("conforme.yml", conforme) == []


def test_aucune_construction_ne_depose_son_enregistrement():
    flux = sorted(WORKFLOWS.glob("*.yml"))
    assert len(flux) >= 8, "relevé des workflows vide : contrôle impossible"
    constructions = sum(
        1
        for f in flux
        for job in (lire_yaml(f).get("jobs") or {}).values()
        for p in job.get("steps") or []
        if p.get("uses", "").startswith("docker/build-push-action@")
    )
    assert constructions >= 3, "aucune construction relevée : contrôle impossible"
    trouves = [e for f in flux for e in ecarts(f.name, lire_yaml(f))]
    assert not trouves, (
        "enregistrement de build déposé en artefact, que rien ne lit (#3744) :\n  "
        + "\n  ".join(trouves)
    )


def test_l_action_buildx_coupe_l_enregistrement_avant_buildx():
    pas = lire_yaml(ACTION_BUILDX)["runs"]["steps"]
    pose = [i for i, p in enumerate(pas) if f"{REGLAGE}=false" in p.get("run", "")]
    assert len(pose) == 1 and 'GITHUB_ENV"' in pas[pose[0]]["run"], (
        f"`buildx-miroir` ne pose plus `{REGLAGE}=false` dans `GITHUB_ENV`"
    )
    buildx = [
        i for i, p in enumerate(pas) if p.get("uses", "").startswith("docker/setup-buildx-action@")
    ]
    assert buildx and pose[0] < min(buildx), "le réglage doit précéder l'installation de buildx"

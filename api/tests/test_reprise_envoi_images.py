"""Un envoi d'image refusé par le registre se reprend une fois (#4400).

Le 31/12/2026, ghcr.io a répondu « blob unknown to registry » à l'envoi d'une image bien
construite. Rien ne le rejouait : la publication a été sautée, et la mise en ligne a attendu
une relance à la main pendant une demi-heure.

Ce que le test tient, dans tout workflow du dépôt :

- chaque étape qui ÉCRIT au registre — construire et pousser, étiqueter, déposer une
  attestation — a une reprise, une seule, après une pause ;
- la reprise rejoue la même chose, mot pour mot (une ancre YAML), et seulement si le premier
  essai a échoué ;
- elle ne masque rien : son échec à elle rougit le job, et l'alerte part ;
- ce que la suite lit (une empreinte) vient de l'essai qui a réussi.

Et une construction refusée n'annule pas les autres (`fail-fast: false`) : saines, elles
n'ont pas à être refaites à la relance.
"""

from __future__ import annotations

import copy
import re

from tests.aides_compose import RACINE, lire_yaml

WORKFLOWS = RACINE / ".github" / "workflows"
IMAGES = WORKFLOWS / "images.yml"

#: Ce qu'une étape fait, son nom et ses conditions mis à part.
CONTENU = ("uses", "run", "with", "env", "shell")


def ecrit_au_registre(etape: dict) -> bool:
    avec = etape.get("with") or {}
    action, script = str(etape.get("uses", "")), str(etape.get("run", ""))
    return (
        (
            action.startswith("docker/build-push-action@")
            and (avec.get("push") is True or "push=true" in str(avec.get("outputs", "")))
        )
        or (action.startswith("actions/attest") and avec.get("push-to-registry") is True)
        or re.search(r"imagetools create|docker push|buildx build.*--push", script) is not None
    )


def fautes(job: dict) -> list[str]:
    """PURE. Ce qui manque à la reprise de chaque envoi d'un job. Vide = conforme."""
    etapes, trouvees, reprises = job.get("steps") or [], [], []
    for rang, etape in enumerate(etapes):
        if not ecrit_au_registre(etape) or rang in reprises:
            continue
        nom, id_ = etape.get("name", "?"), etape.get("id")
        if not id_ or etape.get("continue-on-error") is not True:
            trouvees.append(f"« {nom} » : un refus du registre arrête le job, sans reprise")
            continue
        condition = f"steps.{id_}.outcome == 'failure'"
        suite = [r for r in range(rang + 1, len(etapes)) if etapes[r].get("if") == condition]
        envois = [r for r in suite if ecrit_au_registre(etapes[r])]
        if len(envois) != 1:
            trouvees.append(f"« {nom} » : {len(envois)} reprise(s) sur `{condition}`, il en faut 1")
            continue
        reprise = etapes[envois[0]]
        reprises.append(envois[0])
        if [etape.get(c) for c in CONTENU] != [reprise.get(c) for c in CONTENU]:
            trouvees.append(f"« {nom} » : la reprise ne rejoue pas la même chose")
        if reprise.get("continue-on-error"):
            trouvees.append(f"« {nom} » : l'échec de la reprise ne rougirait pas le job")
        if not any(
            re.search(r"\bsleep \d+", str(etapes[r].get("run", ""))) for r in suite if r < envois[0]
        ):
            trouvees.append(f"« {nom} » : aucune pause avant la reprise")
        for lue in re.findall(rf"\{{\{{[^}}]*steps\.{id_}\.outputs\.\w+[^}}]*\}}\}}", str(etapes)):
            sortie = re.search(rf"steps\.{id_}\.outputs\.(\w+)", lue).group(1)
            if f"steps.{reprise.get('id')}.outputs.{sortie} || steps.{id_}.outputs" not in lue:
                trouvees.append(f"« {nom} » : `{sortie}` ne se lit pas de l'essai qui a réussi")
    return trouvees


def test_chaque_envoi_au_registre_a_sa_reprise():
    releve, manques = 0, []
    for fichier in sorted(WORKFLOWS.glob("*.yml")):
        for nom, job in lire_yaml(fichier)["jobs"].items():
            releve += sum(map(ecrit_au_registre, job.get("steps") or []))
            manques += [f"{fichier.name}, {nom} — {f}" for f in fautes(job)]
    assert not manques, "\n".join(manques)
    assert releve >= 6, f"{releve} envoi(s) relevé(s) : le relevé est cassé"  # cas zéro


def test_une_construction_refusee_n_annule_pas_les_autres():
    for nom, job in lire_yaml(IMAGES)["jobs"].items():
        if "strategy" in job:
            assert job["strategy"].get("fail-fast") is False, nom


def test_le_controle_refuse_chaque_forme_fautive():
    envoi = {"uses": "docker/build-push-action@x", "with": {"push": True}}
    condition = "steps.a.outcome == 'failure'"
    sain = {
        "steps": [
            {"id": "a", "continue-on-error": True, **envoi},
            {"if": condition, "run": "sleep 30"},
            {"id": "b", "if": condition, **envoi},
            {"run": "echo ${{ steps.b.outputs.digest || steps.a.outputs.digest }}"},
        ]
    }
    assert fautes(sain) == []
    assert fautes({"steps": [envoi]})  # la forme d'avant #4400

    def abime(rang: int, **valeurs) -> list[str]:
        job = copy.deepcopy(sain)
        job["steps"][rang].update(valeurs)
        return fautes(job)

    assert abime(0, **{"continue-on-error": False})
    assert abime(1, run="echo")
    assert abime(2, **{"if": "always()"})
    assert abime(2, **{"with": {"push": True, "tags": "autre"}})
    assert abime(2, **{"continue-on-error": True})
    assert abime(3, run="echo ${{ steps.a.outputs.digest }}")
    assert not ecrit_au_registre({**envoi, "with": {"push": False}})  # les images d'une PR

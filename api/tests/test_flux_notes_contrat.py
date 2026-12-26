"""Les notes d'un contrat ne se lisent que par qui lit le contrat.

La règle vit dans `utils/visibility/contrats.notes_du_contrat`, appliquée au lecteur :
le conseil syndical et l'administration, comme les routes `/prestataires/contrats`
(`require_cs_or_admin`). Les « Prochaines échéances » de `GET /flux` (`sante.prochains`)
gardent pour les autres le libellé, le prestataire et la date.

Le test cherche la valeur témoin dans la réponse ENTIÈRE, pas dans un champ : une
sortie ajoutée ailleurs dans le Fil ne lui échapperait pas.
"""

from __future__ import annotations

import ast
import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.models.copropriete import Copropriete
from app.models.core import RoleUtilisateur, StatutUtilisateur
from app.models.prestataires import ContratEntretien, Prestataire
from tests.aides_appareils import jeton_de_tv
from tests.aides_http import (
    client_http,
    moteur_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_sources import modules_app

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

NOTES = "Témoin des notes du contrat"

#: Les seuls modules de `app/` qui lisent `.notes` d'un contrat : la porte, et les
#: exemples que la synthèse IA d'un contrat pose au modèle (demandeur : un modérateur).
LECTEURS_DES_NOTES = {"utils/visibility/contrats.py", "utils/synthese_contrat.py"}
#: Des `.notes` qui ne sont pas celles d'un contrat : le corps reçu d'un bail et d'un objet
#: remis au locataire, écrit par le bailleur sur son propre bail — ou par le conseil sur
#: le bail du locataire arrivant (#3778) ; et les notes d'un bail que le PDF de la fiche du
#: conseil reprend (#3780) — le conseil lit déjà ce bail, notes et objets remis compris
#: (`GET /tous-les-baux`, `require_cs_or_admin`, `BailOut`).
#: `fiches_assemblage` ne les lit pas : il les TAIT à qui n'est pas le bailleur, sur « Ma
#: fiche » (#4026, `test_ma_fiche.py`).
AUTRES_NOTES = {
    "routers/bailleur/baux.py",
    "routers/bailleur/objets.py",
    "routers/bailleur/arrivants.py",
    "routers/admin/fiches_assemblage.py",
    "routers/admin/fiches_pdf_blocs.py",
    "utils/vente_apercu.py",
    "utils/vente_geste.py",
    "utils/vente_annulation.py",
}


@pytest.fixture()
def contrat(moteur) -> None:
    with Session(moteur) as s:
        copro = Copropriete(nom="Témoin", adresse="1 rue Témoin")
        presta = Prestataire(nom="Ascenseurs Témoin", specialite="ascenseur")
        s.add_all([copro, presta])
        s.flush()
        s.add(
            ContratEntretien(
                copropriete_id=copro.id,
                prestataire_id=presta.id,
                libelle="Entretien ascenseur",
                date_debut=date(2024, 1, 1),
                prochaine_visite=date(2099, 1, 1),
                notes=NOTES,
            )
        )
        s.commit()


def _echeance(reponse) -> dict:
    assert reponse.status_code == 200, reponse.text
    (echeance,) = [p for p in reponse.json()["sante"]["prochains"] if p["type"] == "contrat"]
    return echeance


@pytest.mark.parametrize(
    "role, statut",
    [
        (RoleUtilisateur.propriétaire, StatutUtilisateur.copropriétaire_résident),
        (RoleUtilisateur.résident, StatutUtilisateur.locataire),
        (RoleUtilisateur.externe, StatutUtilisateur.syndic),
    ],
)
def test_un_compte_sans_droit_sur_le_contrat_n_en_lit_pas_les_notes(moteur, contrat, role, statut):
    http, _ = client_http(moteur, role, statut=statut)
    #  Le décor dit ce qu'il annonce : ce compte ne lit pas les contrats.
    assert http.get("/prestataires/contrats").status_code == 403
    reponse = http.get("/flux")
    #  Cas zéro : l'échéance est bien servie, seules les notes en sont absentes.
    echeance = _echeance(reponse)
    assert echeance["titre"].startswith("Entretien ascenseur")
    assert echeance["date"] == "2099-01-01"
    assert NOTES not in json.dumps(reponse.json(), ensure_ascii=False)


def _tv(moteur, telephone) -> TestClient:
    """La TV appairée au compte de `telephone` : son seul jeton, sans le cookie du compte."""
    return TestClient(app, headers={"Authorization": f"Bearer {jeton_de_tv(moteur, telephone)}"})


def test_la_tv_d_un_resident_n_en_lit_pas_les_notes(moteur, contrat):
    telephone, _ = client_http(moteur, RoleUtilisateur.résident)
    reponse = _tv(moteur, telephone).get("/flux")
    _echeance(reponse)
    assert NOTES not in json.dumps(reponse.json(), ensure_ascii=False)


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_la_tv_retient_les_notes_que_son_compte_lit(moteur, contrat, role):
    """Les notes d'un contrat sont dans la retenue de la TV (`Portee.retenues`) : l'échéance
    y reste, ses notes non — et le compte, par sa session, les lit toujours."""
    telephone, _ = client_http(moteur, role)
    reponse = _tv(moteur, telephone).get("/flux")
    echeance = _echeance(reponse)
    assert echeance["titre"].startswith("Entretien ascenseur")
    assert echeance["description"] is None
    assert NOTES not in json.dumps(reponse.json(), ensure_ascii=False)
    assert _echeance(telephone.get("/flux"))["description"] == NOTES


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_qui_lit_le_contrat_garde_ses_notes(moteur, contrat, role):
    http, _ = client_http(moteur, role)
    assert _echeance(http.get("/flux"))["description"] == NOTES


def test_les_notes_d_un_contrat_ne_se_lisent_que_par_la_porte():
    """Toute lecture de `.notes` dans `app/` se déclare : une sortie neuve passe par la porte."""
    lecteurs = {
        m.rel
        for m in modules_app(minimum=100)
        for noeud in ast.walk(m.arbre)
        if isinstance(noeud, ast.Attribute) and noeud.attr == "notes"
    }
    assert lecteurs == LECTEURS_DES_NOTES | AUTRES_NOTES

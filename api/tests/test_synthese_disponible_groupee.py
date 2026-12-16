"""La synthèse ✨ proposable, jugée pour toute la liste des contrats en une lecture (#3542).

`lire_contrats` pose `synthese_disponible` pour toute la liste par
`synthese_disponibilite.syntheses_disponibles`, qui lit les documents de tous les contrats
en une requête ; son compte de requêtes est tenu par `test_contrat_nb_documents.py`
(paramètre `assistant`).

Ce fichier tient l'autre moitié : la RÉPONSE, contrat par contrat et pour chaque lecteur,
est celle de la synthèse elle-même — `documents_du_contrat(…, lecteur)`, les documents
qu'elle ferait lire au modèle au nom de ce compte. Le jeu mêle les régimes : sans
catégorie, réservé à l'administration, pièce jointe d'affaire, annexe d'une fiche, et un
contrat rangé aux Archives ; sous trois réglages de l'assistant.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import Document, RoleUtilisateur, Utilisateur
from app.models.prestataires import ContratEntretien
from app.utils.synthese_contrat import documents_du_contrat
from tests.aides_contrats_documents import (
    categorie_reservee,
    contrats_temoins,
    document_de,
    peupler_regimes,
)
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_synthese_contrat import _config as configurer_assistant

LECTEURS = (RoleUtilisateur.admin, RoleUtilisateur.conseil_syndical)

#: Les réglages de l'assistant, et ce que la synthèse proposable devient sous chacun.
REGLAGES = {
    "envoi-actif": {},
    "envoi-coupe": {"llm_envoi_document": "0"},
    "assistant-eteint": {"llm_actif": "0"},
}


def _peupler(moteur) -> dict[str, int]:
    """Un contrat par régime de documents — chacun n'en porte que d'un seul."""
    plein, vide = peupler_regimes(moteur)
    with Session(moteur) as s:
        piece, annexe, reserve, range = contrats_temoins(s, 4)
        ticket_id = s.exec(
            select(Document.ticket_id).where(Document.ticket_id.is_not(None))
        ).first()
        fiche = s.exec(select(Document).where(Document.titre == "contrat-signe")).one()
        document_de(s, piece, "seule-piece-jointe", ticket_id=ticket_id)
        document_de(s, annexe, "seule-annexe", document_parent_id=fiche.id)
        document_de(s, reserve, "seul-reglement", categorie_id=categorie_reservee(s))
        document_de(s, range, "contrat-range")
        s.commit()
    return {
        "plein": plein,
        "vide": vide,
        "piece": piece,
        "annexe": annexe,
        "reserve": reserve,
        "range": range,
    }


def _attendu(moteur, ids: dict[str, int], reglage: str, lecteur_id: int) -> dict[int, bool]:
    if reglage == "assistant-eteint":
        return {i: False for i in ids.values()}
    if reglage == "envoi-coupe":
        return {i: True for i in ids.values()}
    with Session(moteur) as s:
        lecteur = s.get(Utilisateur, lecteur_id)
        return {
            i: bool(documents_du_contrat(s, s.get(ContratEntretien, i), lecteur))
            for i in ids.values()
        }


@pytest.mark.parametrize("role", LECTEURS)
@pytest.mark.parametrize("reglage", list(REGLAGES))
def test_la_synthese_proposable_est_celle_de_chaque_contrat(moteur, role, reglage):
    ids = _peupler(moteur)
    with Session(moteur) as s:
        configurer_assistant(s, **REGLAGES[reglage])
    http, lecteur_id = client_http(moteur, role)
    rangement = http.patch(
        f"/prestataires/contrats/{ids['range']}/archivage", json={"archivee": True}
    )
    assert rangement.status_code == 204, rangement.text

    servis = {}
    for route in ("/prestataires/contrats", "/prestataires/contrats/archives"):
        reponse = http.get(route)
        assert reponse.status_code == 200, reponse.text
        servis |= {c["id"]: c["synthese_disponible"] for c in reponse.json()}

    attendu = _attendu(moteur, ids, reglage, lecteur_id)
    assert {i: servis[i] for i in attendu} == attendu
    #  Le cas zéro, écrit en clair : sous l'envoi actif, une pièce jointe ou une annexe
    #  suffisent, puisque la synthèse les lit ; le texte réservé ne suffit qu'à
    #  l'administration, seule à le lire.
    if reglage == "envoi-actif":
        non_proposables = sorted(n for n, i in ids.items() if not servis[i])
        attendus = ["vide"] if role == RoleUtilisateur.admin else ["reserve", "vide"]
        assert non_proposables == attendus

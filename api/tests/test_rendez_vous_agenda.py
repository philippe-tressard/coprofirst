"""Ajouter une affaire datée à son agenda (#3164) — la porte `utils/rendez_vous` et ses routes.

Ce que ce fichier tient :
- 🔴 un titre ne peut pas écrire une PROPRIÉTÉ du fichier (échappement RFC 5545) ;
- 🔴 rien ne sort d'une affaire réservée au conseil, ni par le fichier ni par les liens ;
- le geste n'existe pas pour une affaire non datée, passée, close ou annulée — servi
  (`agenda_propose`) et refusé par la route (404) par la MÊME règle ;
- la lecture est celle de l'affaire (403 à qui ne la lit pas) ;
- le fichier est servi `text/calendar`, jamais en cache.
"""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models.core import RoleUtilisateur, Ticket
from app.routers.tickets import agenda
from app.utils import horloge
from app.utils.rendez_vous import (
    DESCRIPTION_EN_LIGNE_MAX,
    DUREE_PAR_DEFAUT,
    LARGEUR_LIGNE,
    RendezVousAgenda,
    agenda_propose,
    en_ics,
    liens_en_ligne,
)
from tests.aides_affaire import _compte, _creer, session  # noqa: F401


def _rdv(**champs) -> RendezVousAgenda:
    debut = horloge.maintenant() + timedelta(days=3)
    defaut = dict(
        uid="affaire-1@exemple.test",
        titre="Assemblée générale",
        debut=debut,
        fin=debut + timedelta(hours=2),
        lieu="1 rue Exemple, 75000 Paris — Bât. B",
        description="Ordre du jour : comptes, budget.",
        lien="https://exemple.test/tickets/1",
    )
    return RendezVousAgenda(**{**defaut, **champs})


def _lignes(ics: str) -> list[str]:
    """Les lignes LOGIQUES du fichier : les plis (CRLF + espace) recollés."""
    return ics.replace("\r\n ", "").split("\r\n")


# ── Le fichier iCalendar ──────────────────────────────────────────────────────


def test_un_titre_n_ecrit_pas_de_propriete():
    ics = en_ics(_rdv(titre="AG\r\nATTENDEE:mailto:pirate@exemple.test\nX-Y:1"))
    proprietes = [ligne.split(":", 1)[0] for ligne in _lignes(ics) if ligne]
    assert "ATTENDEE" not in proprietes and "X-Y" not in proprietes
    assert "SUMMARY:AG\\nATTENDEE:mailto:pirate@exemple.test\\nX-Y:1" in _lignes(ics)


def test_virgules_et_points_virgules_sont_echappes():
    ics = en_ics(_rdv(lieu="A, B; C\\D"))
    assert "LOCATION:A\\, B\\; C\\\\D" in _lignes(ics)


def test_lignes_pliees_a_75_octets_en_crlf_sans_couper_un_caractere():
    ics = en_ics(_rdv(description="é" * 300 + "🏠" * 40))
    assert ics.endswith("\r\n") and "\n" not in ics.replace("\r\n", "")
    for brute in ics.split("\r\n"):
        assert len(brute.encode("utf-8")) <= LARGEUR_LIGNE
    assert ("é" * 300 + "🏠" * 40) in "".join(_lignes(ics))


def test_dates_en_utc_et_un_seul_evenement():
    rdv = _rdv()
    lignes = _lignes(en_ics(rdv))
    assert f"DTSTART:{rdv.debut.strftime('%Y%m%dT%H%M%SZ')}" in lignes
    assert f"DTEND:{rdv.fin.strftime('%Y%m%dT%H%M%SZ')}" in lignes
    assert lignes.count("BEGIN:VEVENT") == 1 and lignes[0] == "BEGIN:VCALENDAR"
    assert f"URL:{rdv.lien}" in lignes


def test_sans_description_le_lien_seul():
    ics = en_ics(_rdv(description=""))
    assert "DESCRIPTION:https://exemple.test/tickets/1" in _lignes(ics)


# ── Les agendas en ligne ──────────────────────────────────────────────────────


def test_les_liens_tronquent_la_description_et_portent_le_lien():
    longue = "x" * (DESCRIPTION_EN_LIGNE_MAX + 500)
    liens = liens_en_ligne(_rdv(description=longue))
    for adresse in liens.model_dump().values():
        assert adresse.startswith("https://")
        assert "x" * (DESCRIPTION_EN_LIGNE_MAX + 1) not in adresse
        assert "exemple.test%2Ftickets%2F1" in adresse
    assert "action=TEMPLATE" in liens.google


# ── La règle : agenda_propose ─────────────────────────────────────────────────


def _ticket(**champs) -> Ticket:
    return Ticket(id=1, numero="TK-1", titre="t", description="d", auteur_id=1, **champs)


def test_agenda_propose_datee_a_venir_seulement():
    demain = horloge.maintenant() + timedelta(days=1)
    #  Un INSTANT, pas un jour civil : `agenda_propose` compare la fin à maintenant.
    hier = horloge.maintenant() - timedelta(days=1)
    assert agenda_propose(_ticket()) is False
    assert agenda_propose(_ticket(debut=demain)) is True
    assert agenda_propose(_ticket(debut=hier)) is False
    #  En cours : commencée, pas finie.
    assert agenda_propose(_ticket(debut=hier, fin=demain)) is True
    assert agenda_propose(_ticket(debut=demain, statut="résolu")) is False
    assert agenda_propose(_ticket(debut=demain, statut="annulé")) is False


# ── Les routes ────────────────────────────────────────────────────────────────


def _conseil(session):
    """Les dates d'une affaire ne sont posées que par le conseil (`crud.create_ticket`)."""
    return _compte(session, role=RoleUtilisateur.conseil_syndical)


def _datee(session, auteur, **champs):
    debut = horloge.maintenant() + timedelta(days=5)
    return _creer(session, auteur, categorie="panne", debut=debut, **champs)


def test_la_route_sert_le_rendez_vous_et_agenda_propose_est_servi(session):
    auteur = _conseil(session)
    lu = _datee(session, auteur)
    assert lu.agenda_propose is True
    servi = agenda.agenda_de_l_affaire(lu.id, session=session, user=auteur)
    assert servi.titre == "Visite ascenseur"
    assert servi.description == "Visite trimestrielle."
    assert servi.fin - servi.debut == DUREE_PAR_DEFAUT
    assert servi.lien.endswith(f"/tickets/{lu.id}")
    assert servi.liens.google.startswith("https://calendar.google.com/")


def test_le_fichier_est_du_calendrier_jamais_en_cache(session):
    auteur = _conseil(session)
    lu = _datee(session, auteur)
    reponse = agenda.agenda_ics_de_l_affaire(lu.id, session=session, user=auteur)
    assert reponse.media_type.startswith("text/calendar")
    assert reponse.headers["cache-control"] == "private, no-store"
    assert "inline" in reponse.headers["content-disposition"]
    assert b"SUMMARY:Visite ascenseur" in reponse.body


def test_une_affaire_reservee_au_conseil_ne_sort_que_son_titre(session):
    auteur = _conseil(session)
    lu = _datee(session, auteur, confidentiel=True)
    servi = agenda.agenda_de_l_affaire(lu.id, session=session, user=auteur)
    assert servi.description == ""
    corps = agenda.agenda_ics_de_l_affaire(lu.id, session=session, user=auteur).body
    assert b"trimestrielle" not in corps
    assert all("trimestrielle" not in a for a in servi.liens.model_dump().values())


def test_qui_ne_lit_pas_l_affaire_n_a_pas_son_rendez_vous(session):
    auteur = _conseil(session)
    voisin = _compte(session)
    lu = _datee(session, auteur, confidentiel=True)
    for route in (agenda.agenda_de_l_affaire, agenda.agenda_ics_de_l_affaire):
        with pytest.raises(HTTPException) as refus:
            route(lu.id, session=session, user=voisin)
        assert refus.value.status_code == 403


def test_une_affaire_non_datee_n_a_pas_de_rendez_vous(session):
    auteur = _compte(session)
    lu = _creer(session, auteur, categorie="panne")
    assert lu.agenda_propose is False
    with pytest.raises(HTTPException) as refus:
        agenda.agenda_de_l_affaire(lu.id, session=session, user=auteur)
    assert refus.value.status_code == 404
    assert refus.value.detail == agenda.SANS_RENDEZ_VOUS


def test_les_routes_sont_montees_sous_tickets():
    from app.main import app
    from tests.aides_sources import operations_montees

    gets = {chemin for methode, chemin, _ in operations_montees(app) if methode == "GET"}
    assert {"/tickets/{ticket_id}/agenda", "/tickets/{ticket_id}/agenda.ics"} <= gets


def test_affaire_sans_fin_ou_fin_avant_debut_dure_une_heure():
    from app.utils.rendez_vous import _fin

    debut = horloge.maintenant() + timedelta(days=1)
    assert _fin(SimpleNamespace(debut=debut, fin=None)) == debut + DUREE_PAR_DEFAUT
    assert _fin(SimpleNamespace(debut=debut, fin=debut)) == debut + DUREE_PAR_DEFAUT


def test_les_dates_servies_disent_leur_fuseau(session):
    """Les apps remettent `debut` et `fin` à leur agenda natif : sans `Z`, une date UTC
    naïve se lirait comme une heure locale. `UTCJSONResponse`, la réponse par défaut."""
    import json

    from fastapi.encoders import jsonable_encoder

    from app.utils.reponse_utc import UTCJSONResponse

    auteur = _conseil(session)
    lu = _datee(session, auteur)
    servi = agenda.agenda_de_l_affaire(lu.id, session=session, user=auteur)
    corps = json.loads(UTCJSONResponse(jsonable_encoder(servi)).body)
    assert corps["debut"].endswith("Z") and corps["fin"].endswith("Z")

"""Accueillir une personne en test, et lire le message que le groupe reçoit (#3935, #4342)."""

from __future__ import annotations

from fastapi import BackgroundTasks

from app.models.core import Batiment, ConfigSite, Copropriete, Ticket
from app.routers.bailleur.bienvenue import BienvenueIn, publier_bienvenue
from app.utils.whatsapp_message import construire_message
from tests.aides_location import lot_neuf


def batiment_neuf(session, numero="3") -> Batiment:
    copro = Copropriete(nom="Copro test", adresse="1 rue Test")
    session.add(copro)
    session.commit()
    bat = Batiment(numero=numero, copropriete_id=copro.id)
    session.add(bat)
    session.commit()
    session.refresh(bat)
    return bat


def lot_du_batiment(session, numero, bat=None, type_lot=None):
    lot = lot_neuf(session, numero)
    lot.batiment_id = bat.id if bat else None
    if type_lot:
        lot.type = type_lot
    session.add(lot)
    session.commit()
    return lot


def publier_le_message(session, bail_id, cs, whatsapp=False):
    taches = BackgroundTasks()
    rendu = publier_bienvenue(bail_id, BienvenueIn(partager_whatsapp=whatsapp), taches, cs, session)
    return session.get(Ticket, rendu.ticket_id), rendu, taches


def allumer_le_groupe(session):
    for cle, valeur in {
        "whatsapp_enabled": "1",
        "whatsapp_api_url": "http://whatsapp-bridge:3000",
        "whatsapp_group_id": "groupe-de-test",
    }.items():
        session.merge(ConfigSite(cle=cle, valeur=valeur))
    session.commit()


def message_parti(taches) -> str:
    """Le texte que le groupe reçoit, composé comme le canal le compose."""
    (envoi,) = taches.tasks
    titre, contenu, urgente, perimetre, _photo, config, public, confidentiel = envoi.args
    return construire_message(
        titre, contenu, urgente, perimetre, config, public, confidentiel, **envoi.kwargs
    )

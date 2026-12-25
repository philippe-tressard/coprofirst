"""« Qui a la main sur ce dossier ? » — le mot court du pied de la gouttière.

## Pourquoi (25/12/2026, maquette B, choisie parmi trois)

La carte disait l'état dans sa dernière ligne (« Chez le prestataire »), sans dire
QUI. Le pied de la gouttière porte désormais le mot court — CS, AG, Syndic,
Prestataire, ou l'état final —, et la dernière ligne nomme le ou les prestataires.

## La règle

L'état EST la main : aucun champ de plus en base. Le mot est celui de la colonne du
Kanban (`kanban_tickets`), la même table que la brique d'accueil ; un dossier clos ou
un état sans colonne dit son état (`etat_affaire.libelle_etat`). Une ACTUALITÉ n'est
chez personne : son suivi dit son état, et sans suivi elle ne dit rien.

Les noms ne sont servis que lorsque le dossier EST chez le prestataire : désigné mais
pas encore saisi, il n'a pas la main. Aucun désigné : rien à nommer.

⚠️ Une affaire ABSORBÉE garde l'état hérité de sa principale : le client lit
`fusionnee` d'abord, comme pour `statut_libelle`.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from sqlmodel import Session

from app.models.prestataires import Prestataire
from app.models.tickets import StatutTicket, Ticket
from app.utils.etat_affaire import affaire_close, libelle_etat
from app.utils.kanban_tickets import colonne_du_ticket, colonnes_kanban
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.nature_affaire import est_actualite
from app.utils.prestataires_affaire import libelle, par_affaire
from app.utils.recuperer import precharger
from app.utils.valeurs import valeur


def a_la_main(affaire: Any, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Syndic », « Prestataire », « Résolu »… — vide pour une actualité sans suivi."""
    if est_actualite(affaire):
        return libelle_etat(getattr(affaire, "suivi_actualite", None), langue)
    statut = getattr(affaire, "statut", None)
    colonne = colonne_du_ticket(statut)
    if colonne is None or affaire_close(statut):
        return libelle_etat(statut, langue)
    return next(court for code, _, court in colonnes_kanban(langue) if code == colonne)


def chez_le_prestataire(affaire: Any) -> bool:
    """Le dossier est-il chez le prestataire, à cet instant ?"""
    return valeur(getattr(affaire, "statut", None)) == StatutTicket.chez_prestataire.value


def noms_en_main(session: Session, affaire: Any, prestataire_ids: Sequence[int]) -> str:
    """« Otis, Schindler » si le dossier est chez eux, sinon vide."""
    return libelle(session, prestataire_ids) if chez_le_prestataire(affaire) else ""


def noms_en_main_par_id(session: Session, ticket_ids: set[int]) -> Mapping[int, str]:
    """Le même, pour les dossiers du fil — trois requêtes au plus, quel que soit leur nombre."""
    if not ticket_ids:
        return {}
    tickets = precharger(session, Ticket, ticket_ids)
    listes = par_affaire(session, tickets)
    #  La liste se GARDE le temps des lectures (`precharger`).
    prestataires = precharger(session, Prestataire, {i for ids in listes.values() for i in ids})
    return {t.id: noms_en_main(session, t, listes[t.id]) for t in tickets} if prestataires else {}


__all__ = ["a_la_main", "chez_le_prestataire", "noms_en_main", "noms_en_main_par_id"]

"""Déplacer les Suites d'un transfert vers une autre affaire, sans rien perdre (#1482, #3989).

Sorti de `versement_transfert`, qui porte les gestes et leurs droits ; ici, ce qu'il
advient de chaque Suite, de ses marques et de ses pièces.

🔴 24/12/2026 : c'est le seul endroit des courriels qui SUPPRIME une Suite parce que la
cible aurait déjà son message. La comparaison y était la plus large — marque d'une Suite
supprimée, texte sans date ni ponctuation —, et un message, ou une pièce, disparaissait.
Une Suite n'y part que si la cible affiche tout ce qu'elle dit ; sinon le doublon reste.
"""

from __future__ import annotations

from collections import defaultdict

from sqlmodel import select

from app.models.core import Ticket, TicketEvolution
from app.models.courriel import MessageVerse
from app.models.tickets import StatutTicket
from app.utils.courriel_meme_message import n_ajoute_rien, suite_jumelle
from app.utils.courriel_pieces_jointes import PIECES_SEULES, ajouter_pieces, pieces_neuves
from app.utils.fichiers_sans_porteur import effacer_apres_validation
from app.utils.nature_affaire import est_actualite
from app.utils.photos import parse_photos
from app.utils.valeurs import valeur


def _absorbee_par(session, suite, jumelle, cible: Ticket) -> bool:
    """La cible affiche déjà ce message (`jumelle`) : ses pièces nouvelles y passent, et
    la Suite peut partir. Non, si elle dit autre chose encore — une pièce non reprise,
    une note du conseil —, ou si la description l'affiche et qu'il reste des pièces : une
    description n'en porte pas. Le doublon vaut mieux qu'une perte.

    La mention d'une pièce absente reste : rien ne dit ici que c'est la pièce annoncée.
    """
    neuves = pieces_neuves(session, suite, cible)
    if not n_ajoute_rien(suite, jumelle) or (neuves and jumelle is cible):
        return False
    if neuves:
        ajouter_pieces(jumelle, neuves)
        session.add(jumelle)
    effacer_apres_validation(
        session, [u for u in parse_photos(suite.fichiers_urls) if u not in neuves]
    )
    return True


def garder_les_pieces(session, premiere: TicketEvolution) -> None:
    """La Suite dont le texte décrit désormais l'affaire détachée : elle part, ou ne garde
    que ses pièces — comme à la création par transfert (`joindre_au_transfert`)."""
    if not parse_photos(premiere.fichiers_urls):
        session.delete(premiere)
        return
    entete = (premiere.contenu or "").partition("</p>")[0]
    premiere.contenu = f"{entete}</p><p>{PIECES_SEULES}</p>"
    premiere.contenu_origine, premiere.assiste_ia = None, False
    premiere.type, premiere.ancien_statut, premiere.nouveau_statut = "commentaire", None, None
    session.add(premiere)


def deplacer(session, cible: Ticket, suites, marques, *, neuve: bool) -> None:
    """Chaque Suite passe dans la cible — sauf ce que la cible AFFICHE déjà, reconnu comme
    au versement (`courriel_meme_message.suite_jumelle`, #3989).

    🔴 On comparait les marques et le texte brut : la marque d'une Suite supprimée, une
    relance d'un autre jour ou un montant corrigé faisaient effacer un message que la
    cible n'avait pas. `neuve` : l'affaire qu'on détache n'a rien à comparer.
    """
    deja = set(
        session.exec(select(MessageVerse.empreinte).where(MessageVerse.ticket_id == cible.id)).all()
    )
    #  Lu AVANT de déplacer : deux Suites du même transfert ne se comparent pas entre elles.
    siennes = defaultdict(set)
    for marque in marques:
        siennes[marque.evolution_id].add(marque.empreinte)
    jumelles = {
        s.id: suite_jumelle(session, cible, s.contenu, s.cree_le, siennes[s.id])
        for s in ([] if neuve else suites)
    }
    absorbees: set[int] = set()
    for suite in suites:
        jumelle = jumelles.get(suite.id)
        if jumelle is not None and _absorbee_par(session, suite, jumelle, cible):
            absorbees.add(suite.id)
            session.delete(suite)
            continue
        suite.ticket_id = cible.id
        if suite.type == "etat":
            #  Une réponse du syndic fait avancer l'affaire qui la reçoit, pas
            #  celle qu'elle quitte — même règle qu'au versement
            #  (`reponse_courriel.suite_mise_en_forme`).
            if valeur(cible.statut) == StatutTicket.ouvert.value and not est_actualite(cible):
                suite.ancien_statut = StatutTicket.ouvert.value
                cible.statut = suite.nouveau_statut
            else:
                suite.type, suite.ancien_statut, suite.nouveau_statut = "commentaire", None, None
        session.add(suite)
    for marque in marques:
        if marque.evolution_id in absorbees:
            session.delete(marque)
            continue
        if marque.evolution_id is None and marque.empreinte in deja:
            session.delete(marque)  # un message écarté que la cible a déjà
            continue
        marque.ticket_id = cible.id
        session.add(marque)


__all__ = ["deplacer", "garder_les_pieces"]

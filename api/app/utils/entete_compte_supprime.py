"""Un compte supprimé perd son nom en tête des courriels qu'il a envoyés ou transférés (#4137).

`supprimer_compte` délie l'auteur d'un dossier et de son fil ; le nom, lui, restait dans la
ligne « Mail reçu de X le …, transféré par Y » (`entete_courriel`). Elle devient « Mail reçu
de la part d'un ancien résident le … ». Ce que la personne a écrit ne change pas.

## À qui est une ligne

Rien ne le dit en base pour tous les cas. Dans l'ordre :

1. **l'auteur de la Suite ou du dossier** : il a envoyé le message, ou il l'a transféré ;
2. **« Saisi pour »** : l'auteur du message TRANSFÉRÉ qui a ouvert le dossier ;
3. **la marque du versement** (`MessageVerse`) : l'empreinte porte l'ADRESSE de l'auteur du
   message, recalculée ici avec celle du compte ;
4. **le nom complet du compte**, s'il n'est à aucun autre compte ni au syndic : un message
   transféré par un autre, dont le texte ne redonne pas l'empreinte.

La même ligne recopiée par une fusion est le même message : elle suit.

⚠️ Reste nommé, si le courriel affichait un autre nom que celui du compte (« Cam ») : un
message transféré par un AUTRE dont l'empreinte ne se retrouve pas, et un envoi de pièces
jointes seules, que rien ne distingue des pièces d'un transfert. Et le nom complet, quand un
homonyme est connu et que rien d'autre ne tranche.
"""

from __future__ import annotations

from html import escape

from sqlmodel import Session, col, or_, select

from app.models.core import Ticket, TicketEvolution, Utilisateur
from app.models.courriel import MessageVerse
from app.models.gouvernance import MembreSyndic
from app.utils.courriel_meme_message import empreintes_de
from app.utils.courriel_pieces_jointes import PIECES_SEULES
from app.utils.entete_courriel import (
    AUTEUR_SUPPRIME,
    DEBUT_D_AVANT,
    DEBUT_DE_L_ENTETE,
    TRANSFEREUR_SUPPRIME,
    Entete,
    cle_du_nom,
    entetes,
    reecrire,
)
from app.utils.noms import nom_affiche


def _avec_entete(session: Session, modele, colonne) -> list:
    return list(
        session.exec(
            select(modele).where(
                or_(col(colonne).contains(DEBUT_DE_L_ENTETE), col(colonne).contains(DEBUT_D_AVANT))
            )
        ).all()
    )


def _nom_propre_au_compte(session: Session, compte: Utilisateur) -> str:
    """La clé de son nom — vide si une autre personne connue porte le même."""
    cle = cle_du_nom(nom_affiche(compte.prenom, compte.nom))
    autres = [
        *session.exec(
            select(Utilisateur.prenom, Utilisateur.nom).where(Utilisateur.id != compte.id)
        ).all(),
        *session.exec(
            select(MembreSyndic.prenom, MembreSyndic.nom).where(
                or_(MembreSyndic.user_id.is_(None), MembreSyndic.user_id != compte.id)
            )
        ).all(),
    ]
    return "" if cle in {cle_du_nom(nom_affiche(p, n)) for p, n in autres} else cle


def _du_dossier(ticket: Ticket) -> Entete | None:
    """L'en-tête du message qui a ouvert CE dossier : en tête de sa description, ou sous
    son propre numéro quand une fusion l'a réécrite."""
    for e in entetes(ticket.description):
        titre = e.avant.rpartition("<p>")[2]
        if not e.avant or titre.startswith(f"<strong>{escape(ticket.numero)} — "):
            return e
    return None


def _de_la_suite(suite: TicketEvolution) -> Entete | None:
    """L'en-tête du message que porte cette Suite. Celle qui rouvre un dossier fusionné
    recopie une description : `_du_dossier` la lit chez le dossier absorbé."""
    premieres = entetes(suite.contenu)
    if not premieres or "<strong>Ouverture de " in premieres[0].avant:
        return None
    return premieres[0]


def retirer_le_nom(session: Session, compte: Utilisateur) -> int:
    """Réécrit chaque ligne d'en-tête où ce compte est nommé. Rend le nombre de textes changés.

    À appeler AVANT que la purge délie `auteur_id`. Sans `commit`.
    """
    suites = _avec_entete(session, TicketEvolution, TicketEvolution.contenu)
    dossiers = _avec_entete(session, Ticket, Ticket.description)
    if not suites and not dossiers:
        return 0
    #  Les lignes dont il est, sûrement, l'auteur ; et celles qu'il a transférées.
    auteur: set[str] = set()
    transfereur: set[str] = set()

    marques: dict[int, set[str]] = {}
    for evolution_id, empreinte in session.exec(
        select(MessageVerse.evolution_id, MessageVerse.empreinte).where(
            MessageVerse.evolution_id.is_not(None)
        )
    ).all():
        marques.setdefault(evolution_id, set()).add(empreinte)

    for suite in suites:
        e = _de_la_suite(suite)
        if e is None:
            continue
        if suite.auteur_id == compte.id:
            if e.par is not None:
                transfereur.add(e.ligne)
            elif PIECES_SEULES not in suite.contenu:
                #  Les pièces d'un transfert ont une Suite signée de qui a transféré, sans
                #  le dire : le nom y est peut-être celui d'un autre.
                auteur.add(e.ligne)
        if suite.id in marques and marques[suite.id] & empreintes_de(suite, compte.email):
            auteur.add(e.ligne)
    for dossier in dossiers:
        e = _du_dossier(dossier)
        if e is None:
            continue
        if dossier.auteur_id == compte.id:
            (auteur if e.par is None else transfereur).add(e.ligne)
        #  Sans transfert, l'auteur du message est celui du dossier : « Saisi pour », que le
        #  conseil corrige, désignerait quelqu'un d'autre.
        if e.par is not None and dossier.saisi_pour_user_id == compte.id:
            auteur.add(e.ligne)

    son_nom = _nom_propre_au_compte(session, compte)

    def remplacer(e: Entete) -> tuple[str | None, str | None]:
        est_auteur = e.ligne in auteur or (son_nom and cle_du_nom(e.nom) == son_nom)
        a_transfere = e.ligne in transfereur or (son_nom and cle_du_nom(e.par) == son_nom)
        return (
            f"de {AUTEUR_SUPPRIME}" if est_auteur else None,
            TRANSFEREUR_SUPPRIME if a_transfere else None,
        )

    changes = 0
    for porteur, champ in [
        *((s, "contenu") for s in suites),
        *((d, "description") for d in dossiers),
    ]:
        avant = getattr(porteur, champ)
        apres = reecrire(avant, remplacer)
        if apres != avant:
            setattr(porteur, champ, apres)
            session.add(porteur)
            changes += 1
    return changes


__all__ = ["retirer_le_nom"]

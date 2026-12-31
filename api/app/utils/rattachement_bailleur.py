"""Rattacher automatiquement un LOCATAIRE à son bailleur, par le nom (#1136).

## Pourquoi (arbitré le 24/09/2026)

Signalé à l'écran le 22/09 : « un nouvel utilisateur (ici un locataire) n'a pas
été automatiquement rapproché avec son bailleur ». Le locataire déclare à
l'inscription le nom de son propriétaire (`nom_proprietaire`) ; rien ne s'en
servait, sauf la liste « locataires suggérés » du bailleur. Arbitré :
« rattacher automatiquement un locataire à son bailleur à partir du seul nom ».

## 🔴 Le risque accepté, et ce qui le borne

Un rattachement ouvre au locataire les badges du lot (porteurs dérivés,
`utils/porteurs_acces`). Deux foyers homonymes sont indiscernables par le nom —
c'est le risque que l'arbitrage accepte. Ce module le borne sans le refuser :

- **un seul** bailleur doit porter ce nom — deux homonymes, et rien n'est fait ;
- ce bailleur n'a qu'**un** bail sans locataire, ou à défaut qu'**un** logement ;
- un bail ou un logement au nom d'un autre attend le conseil (`second_locataire/accord`, #4456) ;
- un bail saisi au nom d'un AUTRE n'est pas le sien, ni le logement qu'il occupe : le
  gestionnaire l'apprend et tranche (#4404). Un bail sans nom saisi reste à prendre ;
- le locataire n'est lié à aucun lot ni aucun bail — on ne corrige pas un lien
  posé à la main ;
- chaque rattachement est **journalisé** (`journal_securite`) et **signalé** au
  gestionnaire du site, qui défait d'un geste ce qui serait faux.

Réutilise la comparaison des noms d'`auto_match_service` (`_user_keys`,
`_matches_user`), la même que pour les imports du syndic : deux règles pour
« ce nom est-il le sien ? » divergeraient au premier cas limite.
"""

from __future__ import annotations

from sqlmodel import Session, col, select

from app.models.copropriete import TypeLot
from app.models.notifications import Notification
from app.models.core import (
    LocationBail,
    Lot,
    StatutBail,
    StatutUtilisateur,
    Utilisateur,
)
from app.utils.baux_en_cours import en_attente
from app.utils.nom_valide import cles_de
from app.utils.rapprochement_noms import _matches_user
from app.utils.cloche import redactions, sonner_systeme
from app.utils.destinataires import site_manager_user_id
from app.utils.journal_securite import journaliser_securite
from app.utils.noms import nom_affiche
from app.utils.valeurs import valeur
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.comptes import comptes_ouverts

#: Qui peut louer un lot : un copropriétaire, résident ou non.
STATUTS_BAILLEUR = frozenset(
    {
        StatutUtilisateur.copropriétaire_bailleur.value,
        StatutUtilisateur.copropriétaire_résident.value,
    }
)


def deja_rattache(user: Utilisateur, session: Session) -> bool:
    liens = liens_actifs_de(session, user.id)
    bail = session.exec(select(LocationBail).where(LocationBail.locataire_id == user.id)).first()
    return bool(liens) or bail is not None


def _attend_deja(session: Session, gestionnaire: int, corps: str) -> bool:
    return (
        session.exec(
            select(Notification.id).where(
                Notification.destinataire_id == gestionnaire,
                col(Notification.lue).is_(False),
                col(Notification.corps).in_(redactions(corps)),
            )
        ).first()
        is not None
    )


def prevenir_gestionnaire(
    session: Session,
    titre: str,
    corps: str,
    lien: str = "/admin?onglet=a_traiter",
    *,
    une_fois: bool = False,
) -> None:
    """Signale un rattachement au gestionnaire du site, qui le défait s'il est faux.

    Écrit UNE fois : le rattachement par le bailleur (ci-dessous) et celui que le
    locataire déclare lui-même (`utils/rattachement_locataire`) s'en servent. `une_fois` : pas
    de seconde alerte tant que la même n'est pas lue.
    """
    gestionnaire = site_manager_user_id(session)
    if une_fois and gestionnaire is not None and _attend_deja(session, gestionnaire, corps):
        return
    if gestionnaire is not None:
        sonner_systeme(
            session,
            "rattachement",
            destinataire_id=gestionnaire,
            type="system",
            titre=titre,
            corps=corps,
            lien=lien,
        )


def bailleur_designe(user: Utilisateur, session: Session) -> Utilisateur | None:
    """Le SEUL bailleur actif dont le nom répond à `nom_proprietaire`, ou `None`."""
    if not user.nom_proprietaire:
        return None
    candidats = [
        b
        for b in comptes_ouverts(session)
        if b.id != user.id
        and valeur(b.statut) in STATUTS_BAILLEUR
        and _matches_user(user.nom_proprietaire, cles_de(b))
    ]
    return candidats[0] if len(candidats) == 1 else None


def _signaler_un_autre_nom(
    session: Session, user: Utilisateur, bailleur: Utilisateur, bail: LocationBail
) -> int:
    """Rien n'est rattaché : le gestionnaire sait pourquoi, et peut le faire à la main."""
    from app.utils.locataire_du_bail import noms_affiches

    prevenir_gestionnaire(
        session,
        "Locataire à rattacher à la main",
        f"{nom_affiche(user.prenom, user.nom)} déclare louer à "
        f"{nom_affiche(bailleur.prenom, bailleur.nom)}, mais le bail {bail.id} est au nom de "
        f"{noms_affiches(session, [bail])[bail.id]}. Rien n'a été rattaché : si c'est bien son "
        "logement, choisissez son compte sur le bail.",
    )
    return 0


def demander_confirmation(session: Session, user: Utilisateur, lots: list[Lot], en_place) -> None:
    """Un second locataire que le conseil confirme (`second_locataire/accord`), dit une fois."""
    loues = {i for p in en_place for i in p.lots}
    numeros = ", ".join(lot.numero for lot in lots if lot.id in loues)
    noms = ", ".join(p.nom for p in en_place)
    prevenir_gestionnaire(
        session,
        "Second locataire à confirmer",
        f"{nom_affiche(user.prenom, user.nom)} déclare louer un lot déjà loué à "
        f"{noms} (n° {numeros}). Rien n'a été rattaché : confirmez-le dans "
        "« Deux locataires sur un même lot » de l'Espace CS, ou rattachez-le à la main.",
        lien="/espace-cs",
        une_fois=True,
    )


def rattacher_au_bailleur(user: Utilisateur, session: Session) -> int:
    """Rattache le locataire au bail, sinon au logement, de son bailleur ; rend 0 ou 1.

    Ne committe pas — l'appelant (`auto_match_pour_utilisateur`) le fait.
    """
    if valeur(user.statut) != StatutUtilisateur.locataire.value or deja_rattache(user, session):
        return 0
    bailleur = bailleur_designe(user, session)
    if bailleur is None:
        return 0

    baux = session.exec(
        select(LocationBail).where(
            LocationBail.bailleur_id == bailleur.id,
            LocationBail.locataire_id.is_(None),  # type: ignore[union-attr]
            LocationBail.statut != StatutBail.termine,
        )
    ).all()
    from app.utils.second_locataire.accord import a_confirmer, bail_d_un_autre

    if any(en_attente(session, b) for b in baux):
        #  Deux locataires se suivent sur un lot (#4132) : seul le nom saisi dit lequel s'inscrit.
        from app.utils.locataire_du_bail import saisis_au_nom_de

        baux = saisis_au_nom_de(user, baux)
        if len(baux) != 1:
            return 0
    if len(baux) == 1:
        if bail_d_un_autre(user, baux[0]):
            return _signaler_un_autre_nom(session, user, bailleur, baux[0])
        #  La porte unique : l'inscription fait foi, la saisie s'efface (#3778).
        from app.utils.locataire_du_bail import rattacher_compte

        rattacher_compte(baux[0], user.id, inscription=True)
        session.add(baux[0])
        quoi = f"bail {baux[0].id}"
    else:
        logements = [
            ul.lot_id
            for ul in liens_actifs_de(session, bailleur.id)
            if (lot := session.get(Lot, ul.lot_id)) is not None
            and valeur(lot.type) == TypeLot.appartement.value
        ]
        from app.utils.retour_lot import lots_ecartes

        #  Rendu par lui, ou retiré par son bailleur : rien ne le redonne d'office (#4055).
        if len(set(logements)) != 1 or logements[0] in lots_ecartes(session, user.id):
            return 0
        logement = session.get(Lot, logements[0])
        if en_place := a_confirmer(session, user, [logement.id]):
            demander_confirmation(session, user, [logement], en_place)
            return 0
        #  Le lien ET les badges du logement : la seule porte (#2267).
        from app.utils.rattachement_locataire import lier_locataire

        lier_locataire(session, user.id, [logement])
        quoi = f"lot {logements[0]}"

    #  Des IDENTIFIANTS, jamais un nom : le journal ne porte aucune donnée
    #  personnelle (`test_journal_securite.py`).
    journaliser_securite(
        "rattachement_auto", cible_id=user.id, detail=f"bailleur {bailleur.id} · {quoi}"
    )
    prevenir_gestionnaire(
        session,
        "Locataire rattaché automatiquement",
        f"{nom_affiche(user.prenom, user.nom)} a été rattaché au {quoi} de "
        f"{nom_affiche(bailleur.prenom, bailleur.nom)}, "
        "d'après le nom de propriétaire déclaré. À défaire s'il s'agit d'un homonyme.",
    )
    return 1


__all__ = [
    "bailleur_designe",
    "deja_rattache",
    "demander_confirmation",
    "prevenir_gestionnaire",
    "rattacher_au_bailleur",
]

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
- le bail d'un parent, sous le même nom de famille, reste à ce parent (`baux_saisis_pour`, #4496) —
  sauf si son bailleur n'a que celui-là à donner ;
- un bail saisi au nom d'un AUTRE n'est pas le sien (`nom_du_bail`, #4404), et un logement où vit
  quelqu'un d'une autre famille attend le conseil (`second_locataire/accord`, #4456) : le
  gestionnaire l'apprend. Un bail sans nom, sur un logement où personne n'est, reste à prendre ;
- le locataire n'est lié à aucun lot ni aucun bail — on ne corrige pas un lien
  posé à la main ;
- chaque rattachement est **journalisé** (`journal_securite`) et **signalé** au
  gestionnaire du site, qui défait d'un geste ce qui serait faux.

Le nom du BAILLEUR se compare comme aux imports du syndic (`_user_keys`, `_matches_user`) : deux
règles pour « ce nom est-il le sien ? » divergeraient au premier cas limite.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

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
from app.utils.nom_du_bail import bail_d_un_autre
from app.utils.nom_valide import cles_de
from app.utils.rapprochement_noms import _matches_user
from app.utils.cloche import redactions, sonner_systeme
from app.utils.destinataires import site_manager_user_id
from app.utils.journal_securite import journaliser_securite
from app.utils.lot_des_imports import lots_du_nom
from app.utils.noms import nom_affiche
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.valeurs import valeur
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.comptes import comptes_ouverts

if TYPE_CHECKING:
    from app.utils.second_locataire.personnes import Personne

#: Qui peut louer un lot : un copropriétaire, résident ou non.
STATUTS_BAILLEUR = frozenset(
    {
        StatutUtilisateur.copropriétaire_bailleur.value,
        StatutUtilisateur.copropriétaire_résident.value,
    }
)


#: Où le conseil répond d'un second locataire : l'écran qui les montre tous les deux, sinon les
#: occupants du fichier des lots.
A_L_ECRAN = "/espace-cs"
AU_FICHIER = "/admin?onglet=imports"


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


def lots_du_bailleur(session: Session, bailleur: Utilisateur) -> set[int]:
    """Les lots dont ce compte est copropriétaire — pas celui qu'il loue lui-même."""
    return {
        lien.lot_id
        for lien in liens_actifs_de(session, bailleur.id)
        if valeur(lien.type_lien) in TYPES_COPROPRIETAIRES
    }


def _signaler_un_autre_nom(
    session: Session, user: Utilisateur, bailleur: Utilisateur, bail: LocationBail
) -> int:
    """Rien n'est rattaché : le gestionnaire sait pourquoi, et où répondre. Le locataire du bail y
    reste : on ajoute quelqu'un au logement, on ne le remplace pas."""
    from app.utils.locataire_du_bail import noms_affiches
    from app.utils.second_locataire.detection import se_decide_a_l_ecran

    qui, chez = nom_affiche(user.prenom, user.nom), nom_affiche(bailleur.prenom, bailleur.nom)
    autre = noms_affiches(session, [bail])[bail.id] or "—"
    if se_decide_a_l_ecran(session, user, {bail.lot_id}):
        lien = A_L_ECRAN
        corps = (
            f"{qui} déclare louer à {chez}, mais le bail {bail.id} est au nom de {autre}. Rien n'a "
            "été rattaché : s'il y habite aussi, confirmez-le dans « Deux locataires sur un même "
            "lot » de l'Espace CS."
        )
    else:
        lien = AU_FICHIER
        corps = (
            f"{qui} déclare louer à {chez}, mais le bail {bail.id} est au nom de {autre}. Rien n'a "
            "été rattaché : s'il y habite aussi, ajoutez-le aux occupants du lot dans "
            "Admin › Imports."
        )
    prevenir_gestionnaire(
        session, "Locataire à rattacher à la main", corps, lien=lien, une_fois=True
    )
    return 0


def demander_confirmation(
    session: Session,
    user: Utilisateur,
    lots: list[Lot],
    attendent: dict[int, list[Personne]],
) -> None:
    """Un second locataire que le conseil confirme (`second_locataire/accord`), dit une fois —
    les mêmes lots dans un autre ordre font la même alerte. `attendent` : qui loue, par lot.

    L'alerte ne renvoie à « Deux locataires sur un même lot » que si le cas y est et donne tout ce
    qui est demandé : d'un propriétaire de plusieurs logements, rien n'y dit lequel (`detection`).
    """
    from app.utils.second_locataire.accord import reunir
    from app.utils.second_locataire.detection import se_decide_a_l_ecran

    declares = {lot.id: lot.numero for lot in sorted(lots, key=lambda lot: lot.numero)}
    qui = nom_affiche(user.prenom, user.nom)
    numeros = ", ".join(declares.values())
    pris = ", ".join(n for i, n in declares.items() if i in attendent)
    noms = ", ".join(dict.fromkeys(p.nom for p in reunir(attendent)))
    if se_decide_a_l_ecran(session, user, set(declares)):
        lien = A_L_ECRAN
        corps = (
            f"{qui} attend son rattachement : n° {numeros}. Déjà loué ou promis à {noms} : n° {pris}. "
            "Confirmez-le dans « Deux locataires sur un même lot » de l'Espace CS."
        )
    else:
        lien = AU_FICHIER
        corps = (
            f"{qui} attend son rattachement : n° {numeros}. Déjà loué ou promis à {noms} : n° {pris}. "
            "S'il les loue aussi, ajoutez-le aux occupants de ces lots dans "
            "Admin › Imports."
        )
    prevenir_gestionnaire(session, "Second locataire à confirmer", corps, lien=lien, une_fois=True)


@dataclass
class Proposition:
    """Ce que le bailleur d'un locataire lui donne : un bail, sinon son seul logement."""

    bailleur: Utilisateur
    lot_id: int
    bail: LocationBail | None = None
    #: Sans bail : ceux saisis à son nom chez ce bailleur, cherchés sur tous ses lots.
    siens: list[LocationBail] = field(default_factory=list)
    #: Le bail porte le nom d'un autre.
    autre_nom: bool = False
    #: Ceux qui font attendre le conseil : ils vivent là ou, à défaut, y sont attendus.
    en_place: list[Personne] = field(default_factory=list)

    @property
    def attend(self) -> bool:
        """Le conseil, ou le gestionnaire, répond d'abord : rien d'autre ne se rattache."""
        return self.autre_nom or bool(self.en_place)


def proposer(user: Utilisateur, session: Session) -> Proposition | None:
    """Le bail, sinon le logement, que son bailleur désigne sans ambiguïté. N'écrit rien."""
    if valeur(user.statut) != StatutUtilisateur.locataire.value or deja_rattache(user, session):
        return None
    bailleur = bailleur_designe(user, session)
    if bailleur is None:
        return None
    from app.utils.locataire_du_bail import baux_saisis_pour, saisis_au_nom_de
    from app.utils.second_locataire.accord import a_confirmer

    baux = session.exec(
        select(LocationBail).where(
            LocationBail.bailleur_id == bailleur.id,
            LocationBail.locataire_id.is_(None),  # type: ignore[union-attr]
            LocationBail.statut != StatutBail.termine,
        )
    ).all()
    if any(en_attente(session, b) for b in baux):
        #  Deux locataires se suivent sur un lot (#4132) : seul le nom saisi dit lequel s'inscrit.
        baux = saisis_au_nom_de(user, baux)
        if len(baux) != 1:
            return None
    if len(baux) == 1:
        bail = baux[0]
        if bail_d_un_autre(user, bail):
            return Proposition(bailleur, bail.lot_id, bail, autre_nom=True)
        #  Le seul que son bailleur ait à donner : au nom d'un parent, il est pour elle aussi.
        en_place = a_confirmer(session, user, [bail.lot_id], saisis_au_nom_de(user, baux))
        return Proposition(bailleur, bail.lot_id, bail, en_place=en_place)
    logements = {
        ul.lot_id
        for ul in liens_actifs_de(session, bailleur.id)
        if (lot := session.get(Lot, ul.lot_id)) is not None
        and valeur(lot.type) == TypeLot.appartement.value
    }
    from app.utils.retour_lot import lots_ecartes

    #  Rendu par lui, ou retiré par son bailleur : rien ne le redonne d'office (#4055).
    if len(logements) != 1 or logements & lots_ecartes(session, user.id):
        return None
    (lot_id,) = logements
    #  Partout chez lui, comme « Mes lots » : sur le seul logement, un bail à son nom de famille
    #  passerait pour le sien quand elle a le sien à la cave (#4496).
    chez_lui = lots_du_bailleur(session, bailleur) | lots_du_nom(session)(user.nom_proprietaire)
    partout = {lot_id, *chez_lui, *(b.lot_id for b in baux)}
    siens = baux_saisis_pour(session, user, sorted(partout))
    en_place = a_confirmer(session, user, [lot_id], siens)
    return Proposition(bailleur, lot_id, siens=siens, en_place=en_place)


def rattacher_au_bailleur(user: Utilisateur, session: Session) -> int:
    """Rattache le locataire au bail, sinon au logement, de son bailleur ; rend 0 ou 1.

    Ne committe pas — l'appelant (`auto_match_pour_utilisateur`) le fait.
    """
    proposition = proposer(user, session)
    if proposition is None:
        return 0
    bailleur, bail = proposition.bailleur, proposition.bail
    lots = [session.get(Lot, proposition.lot_id)]
    if proposition.autre_nom:
        return _signaler_un_autre_nom(session, user, bailleur, bail)
    if proposition.en_place:
        demander_confirmation(session, user, lots, {proposition.lot_id: proposition.en_place})
        return 0
    if bail:
        #  La porte unique : l'inscription fait foi, la saisie s'efface (#3778).
        from app.utils.locataire_du_bail import rattacher_compte

        rattacher_compte(bail, user.id, inscription=True)
        session.add(bail)
        quoi = f"bail {bail.id}"
    else:
        #  Le lien ET les badges du logement : la seule porte (#2267).
        from app.utils.rattachement_locataire import rejoindre

        rejoindre(session, user, lots, saisis=proposition.siens)
        quoi = f"lot {proposition.lot_id}"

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
    "lots_du_bailleur",
    "prevenir_gestionnaire",
    "proposer",
    "rattacher_au_bailleur",
]

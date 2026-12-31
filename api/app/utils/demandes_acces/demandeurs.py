"""À qui est une demande de badge : un compte, ou une personne qui n'en a pas (#4370).

« Les accepter aussi » (30/12/2026) : un locataire que seul son bail décrit, un propriétaire que
seul le fichier des lots nomme (`utils/annuaire_sans_compte`). Le conseil saisit leur demande, qui
suit le même parcours — stock, affectation, remise, facturation. Deux différences :

- **rien ne leur est envoyé** : ni cloche, ni courriel, ni récap, même si leur bail porte une
  adresse — leur bailleur, s'il a un compte, l'apprend comme toujours ;
- **la demande garde leur nom**, écrit à la saisie : elle s'efface en entier un an après sa fin
  (`conservation`), là où celle d'un compte part avec lui.

Locataire : `bail_id` le désigne, dès la saisie. Propriétaire : `bail_id` est vide.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional

from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail
from app.models.core import Utilisateur
from app.models.demandes_acces import EtapeDemandeAcces
from app.models.validations import CommandeAcces
from app.utils import horloge
from app.utils.annuaire_sans_compte import Annuaire, Mention
from app.utils.bailleur_du_lot import coproprietaires_des_lots
from app.utils.baux_en_cours import clause_en_place, en_attente
from app.utils.demandes_acces import etapes
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.lots_rattaches import est_au_lot, loue_le_lot
from app.utils.nom_valide import nom_de
from app.utils.noms import cle_de_personne, contexte_personne, nom_affiche, nom_du_fichier_affiche
from app.utils.rapprochement_noms import nomme_la_personne, rien_que_son_nom
from app.utils.recuperer import ou_rien, precharger


def compte(session: Session, commande: CommandeAcces) -> Optional[Utilisateur]:
    return ou_rien(session, Utilisateur, commande.user_id)


def nom(session: Session, commande: CommandeAcces) -> str:
    """« Prénom NOM » ; vide si le compte a disparu."""
    qui = compte(session, commande)
    return nom_affiche(qui.prenom, qui.nom) if qui else (commande.demandeur_nom or "")


def contexte(session: Session, commande: CommandeAcces) -> dict:
    """Le demandeur, pour un courriel au conseil."""
    if qui := compte(session, commande):
        return contexte_personne(qui)
    entier = nom(session, commande)
    return {"prenom": "", "nom": entier, "affiche": entier}


def rejoindre_le_compte(session: Session, bail: LocationBail) -> None:
    """Ce bail a maintenant un compte : les demandes saisies à SON nom deviennent les siennes,
    closes comprises. Il les suit, elles partent avec son compte, et le nom saisi s'efface.

    🔒 Le nom décide, pas le bail : il peut passer à qui la demande ne nomme pas — un proche, le
    locataire suivant, une correction. Elle garde alors son nom et sa règle d'un an ; donnée à un
    autre, elle ne se reprendrait plus. Un nom de famille saisi seul suffit. Sans `commit`."""
    qui = ou_rien(session, Utilisateur, bail.locataire_id)
    if qui is None:
        return
    famille, prenom = nom_de(qui)
    for commande in _sans_compte(session, CommandeAcces.bail_id == bail.id):
        if rien_que_son_nom(commande.demandeur_nom, prenom, famille):
            _donner(session, commande, qui)


def rejoindre_le_proprietaire(session: Session) -> None:
    """Le propriétaire que le fichier des lots nommait a maintenant un compte, rattaché à son lot :
    la demande saisie à SON nom pour ce lot devient la sienne, close comprise (#4404).

    🔒 Le nom ET le prénom, et rien d'autre : le lot est peut-être à plusieurs, ou au compte d'un
    proche. Une indivision, un nom de famille seul, deux comptes de ce lot au même nom — un doute la
    laisse telle quelle. Un homonyme d'un autre foyer n'en est pas un : le conseil a déjà dit à qui
    est le lot (`lots_du_nom`). Un balayage, rejouable sans effet (`apres_rattachement`). Sans
    `commit`."""
    attendent = _sans_compte(session, col(CommandeAcces.bail_id).is_(None))
    inscrits = coproprietaires_des_lots(session, {c.lot_id for c in attendent})
    for commande in attendent:
        comptes = precharger(session, Utilisateur, inscrits[commande.lot_id])
        siens = [c for c in comptes if _ne_nomme_que(commande.demandeur_nom, *nom_de(c))]
        if len(siens) == 1:
            _donner(session, commande, siens[0])
            #  Ce que `facturation.payeur` lira : il l'a faite en propriétaire, c'est lui qui paie.
            #  Deux rattachements en même temps ne l'écrivent qu'une fois.
            session.execute(
                insert(EtapeDemandeAcces)
                .values(
                    commande_id=commande.id,
                    etape=etapes.EN_PROPRIETAIRE,
                    fait_le=horloge.maintenant(),
                )
                .on_conflict_do_nothing()
            )


def _sans_compte(session: Session, condition) -> Sequence[CommandeAcces]:
    return session.exec(
        select(CommandeAcces).where(col(CommandeAcces.user_id).is_(None), condition)
    ).all()


def _ne_nomme_que(saisi: Optional[str], famille: str, prenom: str) -> bool:
    return nomme_la_personne(saisi, famille, prenom) and rien_que_son_nom(saisi, prenom, famille)


def _donner(session: Session, commande: CommandeAcces, qui: Utilisateur) -> None:
    commande.user_id, commande.demandeur_nom = qui.id, None
    session.add(commande)


def bail_en_place(session: Session, commande: CommandeAcces) -> Optional[LocationBail]:
    """Le bail par lequel le demandeur a ce lot aujourd'hui, s'il le loue."""
    le_sien = (
        LocationBail.id == commande.bail_id
        if commande.sans_compte
        else LocationBail.locataire_id == commande.user_id
    )
    return session.exec(
        select(LocationBail).where(
            LocationBail.lot_id == commande.lot_id, le_sien, clause_en_place()
        )
    ).first()


def encore_au_lot(session: Session, commande: CommandeAcces) -> bool:
    """Ce lot est toujours le sien : son compte, son bail, ou le fichier des lots le dit."""
    if not commande.sans_compte:
        return est_au_lot(session, commande.user_id, commande.lot_id)
    if commande.bail_id is not None:
        return bail_en_place(session, commande) is not None
    #  Un lot vendu n'est plus à celui que le fichier nommait (#4128).
    nomme = nom_du_fichier_affiche(nom_du_fichier_par_lot(session).get(commande.lot_id))
    return bool(nomme) and cle_de_personne(nomme) == cle_de_personne(commande.demandeur_nom)


def loue(session: Session, commande: CommandeAcces) -> bool:
    """Le demandeur loue ce lot. Sans compte, son bail le dit même effacé depuis : le facturer
    comme propriétaire enverrait la note au locataire."""
    if commande.sans_compte:
        return commande.bail_id is not None
    return loue_le_lot(session, commande.user_id, commande.lot_id)


def mentions(session: Session, reference: str, par_admin: bool) -> list[Mention]:
    """Les lots de la personne SANS compte de cette référence — vide si elle n'en désigne plus.

    Un lot une fois, à son premier titre. Celui dont le bail attend le départ du locataire
    précédent n'en est pas : ce bail ne donne encore aucun badge (`baux_en_cours`).
    """
    vues: dict[int, Mention] = {}
    for m in Annuaire.lire(session, par_admin).personne(reference):
        if m.bail is None or not en_attente(session, m.bail):
            vues.setdefault(m.lot.id, m)
    return list(vues.values())


__all__ = [
    "bail_en_place",
    "compte",
    "contexte",
    "encore_au_lot",
    "loue",
    "mentions",
    "nom",
    "rejoindre_le_compte",
    "rejoindre_le_proprietaire",
]

"""Ce qu'une demande close garde de quelqu'un, et combien de temps (#4370).

La demande reste : elle dit quel badge est parti chez qui, et ce qu'il a coûté. Ce que les gens y
ont ÉCRIT ne sert plus un an après, et s'efface :

- le commentaire du demandeur, celui du conseil, le motif d'un refus : un an après la fin de la
  demande ou, si elle ne finit pas, après le dernier geste fait sur elle ;
- le nom tapé de qui a remis le badge : un an après la remise, même si la facturation traîne.

La demande part avec le compte. Celle d'une personne SANS compte (`demandeurs`) n'en a pas à suivre :
elle s'efface en entier, avec le nom qu'elle porte, un an après sa fin — ou, si elle reste ouverte,
après le dernier geste fait sur elle. Jouée chaque nuit, une famille de `maintenance.FAMILLES`. La
politique de confidentialité compose sa durée de cette constante. Et plus tôt si la personne le
demande (`effacer`, #4404) : l'administrateur la supprime. Dans les deux cas partent aussi les
notifications qui la nommaient ; le badge posé, lui, reste au lot.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, update
from sqlmodel import Session, col, select

from app.models.core import Notification, Utilisateur
from app.models.validations import CommandeAcces, StatutCommande
from app.utils.demandes_acces import etapes
from app.utils.demandes_acces.etapes import Faites
from app.utils.entete_compte_supprime import nom_propre_au_compte
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import rien_que_son_nom
from app.utils.recuperer import ou_404

CONSERVATION_TEXTES_JOURS = 365


def _vider(session: Session, colonnes: tuple, echue) -> int:
    """Vide ces colonnes sur les demandes échues qui en portent une."""
    return session.execute(
        update(CommandeAcces)
        .where(echue, or_(*(col(c).is_not(None) for c in colonnes)))
        .values({c: None for c in colonnes})
        .execution_options(synchronize_session=False)
    ).rowcount


def purger(session: Session, maintenant: datetime) -> int:
    """Efface ce qui est échu, et rend le compte des demandes touchées. Sans `commit` : l'appelant
    valide."""
    limite = maintenant - timedelta(days=CONSERVATION_TEXTES_JOURS)
    fin = func.coalesce(CommandeAcces.traite_le, CommandeAcces.mouvement_le, CommandeAcces.cree_le)
    echues = session.exec(
        select(CommandeAcces).where(col(CommandeAcces.user_id).is_(None), fin < limite)
    ).all()
    for commande in echues:
        _supprimer(session, commande)
    textes = (CommandeAcces.motif, CommandeAcces.commentaire_cs, CommandeAcces.motif_refus)
    return (
        len(echues)
        + _vider(session, textes, fin < limite)
        + _vider(
            session, (CommandeAcces.remis_par_nom,), col(CommandeAcces.remis_le) < limite.date()
        )
    )


def effacable(commande: CommandeAcces, deja: Faites) -> bool:
    """PURE. La demande d'un compte part avec lui. Celle dont le badge est posé se termine d'abord :
    il reste à le remettre et à le facturer."""
    a_terminer = commande.statut == StatutCommande.en_attente and etapes.affectee(deja)
    return commande.sans_compte and not a_terminer


def effacer(session: Session, commande: CommandeAcces) -> None:
    """La personne sans compte demande l'effacement de ses données : sa demande part sans attendre
    un an. 409 si elle ne s'efface pas d'ici. Sans `commit`."""
    ou_404(session, CommandeAcces, commande.id, "Demande", verrou=True)
    if not effacable(commande, etapes.faites(session, [commande.id])[commande.id]):
        if commande.sans_compte:
            raise HTTPException(
                409, "Un badge est déjà posé pour cette demande : terminez-la avant de la supprimer"
            )
        raise HTTPException(409, "La demande d'une personne inscrite part avec son compte")
    _supprimer(session, commande)


def _supprimer(session: Session, commande: CommandeAcces) -> None:
    """La demande sans compte, et les notifications qui citent son nom. Celles du conseil portent
    son lien. Celle du bailleur, non : c'est la première à ce nom posée à la saisie — ni celle d'une
    autre demande de la même personne, ni le nom du lot, qui a pu changer depuis. Les étapes partent
    par la base."""
    #  Ici : `gestes` envoie des courriels, dont les textes livrés lisent la durée de ce module.
    from app.utils.demandes_acces.gestes import LIEN_DU_BAILLEUR, lien_demande

    du_bailleur = (
        select(Notification.id)
        .where(
            Notification.type == "vigik",
            Notification.lien == LIEN_DU_BAILLEUR,
            col(Notification.corps).startswith(f"{commande.demandeur_nom} — ", autoescape=True),
            Notification.cree_le >= commande.cree_le,
            Notification.cree_le < commande.cree_le + timedelta(minutes=1),
        )
        .order_by(col(Notification.cree_le), col(Notification.id))
        .limit(1)
    )
    session.execute(
        delete(Notification)
        .where(
            or_(
                Notification.lien == lien_demande(commande),
                col(Notification.id).in_(du_bailleur),
            )
        )
        .execution_options(synchronize_session=False)
    )
    session.delete(commande)


def oublier_le_remettant(session: Session, compte: Utilisateur) -> None:
    """Son compte part : son nom, tapé à la main sur la remise d'un AUTRE, part avec lui. Son nom
    complet seulement, et s'il n'est à personne d'autre (`nom_propre_au_compte`, #4137) — un nom
    de famille seul peut être celui d'un proche. Sans `commit`."""
    if not nom_propre_au_compte(session, compte):
        return
    entier = nom_affiche(compte.prenom, compte.nom)
    for commande in session.exec(
        select(CommandeAcces).where(col(CommandeAcces.remis_par_nom).is_not(None))
    ).all():
        saisi = commande.remis_par_nom
        #  Dans les deux sens : ni un mot de plus, ni un de moins, civilité mise à part.
        if rien_que_son_nom(saisi, compte.prenom, compte.nom) and rien_que_son_nom(
            entier, saisi, None
        ):
            commande.remis_par_nom = None
            session.add(commande)


__all__ = ["CONSERVATION_TEXTES_JOURS", "effacable", "effacer", "oublier_le_remettant", "purger"]

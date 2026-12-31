"""Ce qu'une demande close garde de quelqu'un, et combien de temps (#4370).

La demande reste : elle dit quel badge est parti chez qui, et ce qu'il a coûté. Ce que les gens y
ont ÉCRIT ne sert plus un an après, et s'efface :

- le commentaire du demandeur, celui du conseil, le motif d'un refus : un an après la fin de la
  demande ou, si elle ne finit pas, après le dernier geste fait sur elle ;
- le nom tapé de qui a remis le badge : un an après la remise, même si la facturation traîne.

La demande part avec le compte. Celle d'une personne SANS compte (`demandeurs`) n'en a pas à suivre :
elle s'efface en entier, avec le nom qu'elle porte, un an après sa fin — ou, si elle reste ouverte,
après le dernier geste fait sur elle. Jouée chaque nuit, une famille de `maintenance.FAMILLES`. La
politique de confidentialité compose sa durée de cette constante.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete, func, or_, update
from sqlmodel import Session, col, select

from app.models.core import Utilisateur
from app.models.validations import CommandeAcces
from app.utils.entete_compte_supprime import nom_propre_au_compte
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import rien_que_son_nom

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
    supprimees = session.execute(
        delete(CommandeAcces)
        .where(col(CommandeAcces.user_id).is_(None), fin < limite)
        .execution_options(synchronize_session=False)
    ).rowcount
    textes = (CommandeAcces.motif, CommandeAcces.commentaire_cs, CommandeAcces.motif_refus)
    return (
        supprimees
        + _vider(session, textes, fin < limite)
        + _vider(
            session, (CommandeAcces.remis_par_nom,), col(CommandeAcces.remis_le) < limite.date()
        )
    )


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


__all__ = ["CONSERVATION_TEXTES_JOURS", "oublier_le_remettant", "purger"]

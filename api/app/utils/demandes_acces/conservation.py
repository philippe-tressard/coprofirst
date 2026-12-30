"""Ce qu'une demande close garde de quelqu'un, et combien de temps (#4370).

La demande reste : elle dit quel badge est parti chez qui, et ce qu'il a coûté. Ce que les gens y
ont ÉCRIT — le commentaire du demandeur, celui du conseil, le motif d'un refus, le nom de qui a
remis le badge — ne sert plus un an après : il s'efface. La demande part avec le compte.

Jouée chaque nuit, une famille de `maintenance.FAMILLES`. La politique de confidentialité compose
sa durée de cette constante.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import or_, update
from sqlmodel import Session, col, select

from app.models.core import Utilisateur
from app.models.validations import CommandeAcces
from app.utils.entete_compte_supprime import nom_propre_au_compte
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import rien_que_son_nom

CONSERVATION_TEXTES_JOURS = 365


def purger(session: Session, maintenant: datetime) -> int:
    """Efface les textes échus. Sans `commit` : l'appelant valide."""
    textes = (
        CommandeAcces.motif,
        CommandeAcces.commentaire_cs,
        CommandeAcces.motif_refus,
        CommandeAcces.remis_par_nom,
    )
    return session.execute(
        update(CommandeAcces)
        .where(
            col(CommandeAcces.traite_le) < maintenant - timedelta(days=CONSERVATION_TEXTES_JOURS),
            or_(*(col(texte).is_not(None) for texte in textes)),
        )
        .values(motif=None, commentaire_cs=None, motif_refus=None, remis_par_nom=None)
        .execution_options(synchronize_session=False)
    ).rowcount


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

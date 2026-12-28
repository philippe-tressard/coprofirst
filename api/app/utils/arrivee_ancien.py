"""L'ancien copropriétaire nommé dans une arrivée déclarée : quand ce nom s'efface (#4130).

Il ne sert qu'à reconnaître le lot acheté. Il part dès que la vente est enregistrée ou que le lot
est rattaché, avant le reste de la déclaration (`arrivee_declaree`).
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, col, select

from app.models.arrivees import ArriveeDeclaree
from app.models.core import Utilisateur
from app.utils.nom_valide import cle_de
from app.utils.rapprochement_noms import _cle_de_nom


def oublier_l_ancien(session: Session, utilisateur_ids: set[int]) -> None:
    lignes = select(ArriveeDeclaree).where(
        col(ArriveeDeclaree.utilisateur_id).in_(utilisateur_ids),
        col(ArriveeDeclaree.ancien_coproprietaire).is_not(None),
    )
    for arrivee in session.scalars(lignes).all():
        arrivee.ancien_coproprietaire = None
        session.add(arrivee)


def oublier_l_ancien_de(session: Session, nom: Optional[str], prenom: Optional[str]) -> None:
    """L'acheteur est écrit en toutes lettres, pas désigné par son compte : la vente est tout de
    même enregistrée, et ce nom promis à l'effacement avec elle. Sans prénom écrit, le nom
    suffit, ou celui de sa société. Un nom sans lettre latine ni chiffre ne désigne personne : sa
    clé est vide, comme celle d'une société absente. Ne committe pas."""
    nom, prenom = _cle_de_nom(nom), _cle_de_nom(prenom)
    if not nom:
        return
    comptes = session.exec(
        select(Utilisateur)
        .join(ArriveeDeclaree, col(ArriveeDeclaree.utilisateur_id) == Utilisateur.id)
        .where(col(ArriveeDeclaree.ancien_coproprietaire).is_not(None))
    ).all()
    oublier_l_ancien(
        session,
        {
            c.id
            for c in comptes
            if (prenom and (nom, prenom) == cle_de(c))
            or (not prenom and nom in (cle_de(c)[0], _cle_de_nom(c.societe)))
        },
    )


__all__ = ["oublier_l_ancien", "oublier_l_ancien_de"]

"""Le nom à inscrire sur l'interphone et la boîte aux lettres, quand ce n'est pas celui du compte (#4130).

Il part avec la démarche d'arrivée, puis ne reste que dans son dossier de suivi : c'est ce que
promet la politique de confidentialité. La notification au conseil y renvoie donc sans le recopier,
et l'annonce aux voisins ne le reprend pas.
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, col, or_, select

from app.models.core import MembreCS, Utilisateur
from app.utils.arrivee_declaree import nom_a_inscrire
from app.utils.cloche import sonner_systeme
from app.utils.destinataires import site_manager_user_id
from app.utils.noms import nom_affiche
from app.utils.ticket_arrivant import TITRE as DOSSIER
from app.utils.ticket_arrivant import nom_du_dossier


def nom_demande(session: Session, compte: Utilisateur, saisi: Optional[str]) -> str:
    """Celui qu'on vient de saisir (vidé : le nom du compte), sinon celui que la personne a déclaré,
    sinon celui du dossier d'une démarche déjà envoyée. Vide si c'est le nom du compte."""
    if saisi is not None:
        demande = saisi.strip()
    else:
        demande = nom_a_inscrire(session, compte.id) or nom_du_dossier(session, compte.id) or ""
    return "" if demande == nom_affiche(compte.prenom, compte.nom) else demande


def membres_de_l_interphone(session: Session, batiment_id: Optional[int]) -> list[int]:
    """Qui change le nom : le conseil du bâtiment et le gestionnaire du site, chacun une fois."""
    choix = []
    if batiment_id:
        choix.append(col(MembreCS.batiment_id) == batiment_id)
    if (gestionnaire := site_manager_user_id(session)) is not None:
        choix.append(col(MembreCS.user_id) == gestionnaire)
    if not choix:
        return []
    membres = session.exec(
        select(MembreCS.user_id).where(col(MembreCS.user_id).is_not(None), or_(*choix))
    ).all()
    return list(dict.fromkeys(membres))


def demander_au_conseil(
    session: Session,
    membres: list[int],
    nom_complet: str,
    bat_str: str,
    ancien_str: str,
    autre_nom: bool,
) -> None:
    """La notification « interphone » à ces membres du conseil. Ne committe pas."""
    dossier = DOSSIER
    for membre_id in membres:
        sonner_systeme(
            session,
            "tache_du_conseil",
            destinataire_id=membre_id,
            type="system",
            titre="Accueil — Demande d'ajout sur l'interphone",
            corps=(
                (
                    "Merci d'ajouter sur l'interphone du bâtiment concerné le nom demandé par "
                    f"**{nom_complet}**{bat_str}{ancien_str}. "
                    f"Il est écrit dans son dossier « {dossier} »."
                )
                if autre_nom
                else (
                    f"Merci d'ajouter le nom **{nom_complet}**{bat_str}{ancien_str} "
                    "sur l'interphone du bâtiment concerné."
                )
            ),
        )


__all__ = ["demander_au_conseil", "membres_de_l_interphone", "nom_demande"]

"""Ce qu'on dit d'un compte qui a changé de nom : au gestionnaire du site, qui le confirme, et au
conseil quand une autre personne porte déjà ce nom (27/12/2026, `utils/homonymes`)."""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import Utilisateur
from app.utils.depart_compte.message import avertir_le_conseil
from app.utils.homonymes import d_un_autre_foyer
from app.utils.nom_valide import ancien_nom, changer_son_nom
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.rattachement_bailleur import prevenir_gestionnaire


def _affiche(compte: Utilisateur) -> tuple[str, str]:
    return _cle_de_nom(compte.nom), _cle_de_nom(compte.prenom)


def changer_et_prevenir(
    session: Session, compte: Utilisateur, nom: str | None, prenom: str | None
) -> None:
    """La personne change son nom (`nom_valide.changer_son_nom`). Ne committe pas."""
    deja_en_attente, montre = ancien_nom(compte), _affiche(compte)
    changer_son_nom(compte, nom, prenom)
    avant, nouveau = ancien_nom(compte), nom_affiche(compte.prenom, compte.nom)
    if avant is None or _affiche(compte) == montre:
        return
    if not deja_en_attente:
        #  Une fois, au premier changement : tant qu'il n'est pas confirmé, la liste le dit.
        prevenir_gestionnaire(
            session,
            "Un compte a changé de nom",
            f"{avant} s'appelle désormais {nouveau}. Confirmez ce nom sur son compte pour qu'il "
            "serve à reconnaître ses lots.",
            lien="/admin?onglet=utilisateurs",
        )
    if d_un_autre_foyer(session, compte, compte.nom, compte.prenom or ""):
        avertir_le_conseil(
            session,
            "Deux personnes portent le même nom",
            f"{avant} s'appelle désormais {nouveau}, comme une autre personne de la copropriété. "
            "Aucun lot ne lui est attribué sur ce nom : c'est au conseil de dire lesquels sont à elle.",
            lien=f"/espace-cs/fiches?personne={compte.id}",
        )


__all__ = ["changer_et_prevenir"]

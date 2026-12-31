"""Le nom d'un compte qui sert à le RAPPROCHER d'un lot, d'un bail ou d'une fiche.

Le conseil valide un compte sous un nom ; la personne peut ensuite le changer depuis son profil.
Le nouveau s'affiche partout aussitôt, mais les rapprochements par le nom (fichiers du syndic,
bailleur, vente, annuaire, personne aidée) gardent celui que le conseil a validé, jusqu'à ce que
l'administration confirme ou corrige le nouveau.

`Utilisateur.nom_valide` et `prenom_valide` ne sont remplis que dans cet intervalle : vides, le nom
affiché est le nom validé. Un rapprochement lit `nom_de` ou `cles_de`, jamais `compte.nom`.
🔒 `test_nom_valide.py`.
"""

from __future__ import annotations

from typing import Optional, Protocol

from app.models.core import Utilisateur
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import _cle_de_nom, _user_keys


class Nomme(Protocol):
    """Un compte, ou l'acheteur sans compte d'une vente (`ventes.Identite`), qui n'a qu'un nom."""

    nom: str
    prenom: str


def nom_de(compte: Nomme) -> tuple[str, str]:
    """`(nom, prénom)` que le conseil a validés."""
    valide = getattr(compte, "nom_valide", None)
    if valide is None:
        return compte.nom or "", compte.prenom or ""
    return valide, compte.prenom_valide or ""


def cles_de(compte: Nomme) -> set[str]:
    return _user_keys(*nom_de(compte))


def cle_de(compte: Nomme) -> tuple[str, str]:
    """`(nom, prénom)` réduits à leur forme de comparaison."""
    nom, prenom = nom_de(compte)
    return _cle_de_nom(nom), _cle_de_nom(prenom)


def noms_connus(compte: Utilisateur) -> tuple[tuple[str, str], ...]:
    """Les clés `(nom, prénom)` sous lesquelles la personne est connue : validée, et affichée.

    Pour RECONNAÎTRE quelqu'un que l'on tient déjà (`liaison_annuaire.lien_a_revoir`) ; désigner un
    compte par son nom reste à `cle_de`."""
    return cle_de(compte), (_cle_de_nom(compte.nom), _cle_de_nom(compte.prenom))


def changer_son_nom(compte: Utilisateur, nom: Optional[str], prenom: Optional[str]) -> None:
    """La personne change son nom : celui que le conseil a validé se garde. Une casse, un accent ou
    un trait d'union ne sont pas un changement. Ne committe pas."""
    valide = nom_de(compte)
    cle = cle_de(compte)
    if nom is not None:
        compte.nom = nom
    if prenom is not None:
        compte.prenom = prenom
    confirmer(compte)
    if cle_de(compte) != cle:
        compte.nom_valide, compte.prenom_valide = valide


def confirmer(compte: Utilisateur) -> None:
    """Le nom affiché devient le nom validé."""
    compte.nom_valide = compte.prenom_valide = None


def ancien_nom(compte: Utilisateur) -> Optional[str]:
    """Le nom validé, quand la personne en affiche un autre que personne n'a confirmé."""
    if compte.nom_valide is None:
        return None
    return nom_affiche(compte.prenom_valide, compte.nom_valide)


__all__ = [
    "ancien_nom",
    "changer_son_nom",
    "cle_de",
    "cles_de",
    "confirmer",
    "nom_de",
    "noms_connus",
]

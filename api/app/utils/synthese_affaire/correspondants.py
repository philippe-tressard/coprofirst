"""En tête d'un courriel versé, l'assistant lit un RÔLE, pas un nom (#4137, 26/12/2026).

`rassemblement` désigne chaque auteur par son rôle, puis joignait le texte tel quel : la
ligne « Mail reçu de X le …, transféré par Y » (`entete_courriel`) y remettait les noms.
Elle part désormais « Mail reçu du syndic le …, transféré par le conseil syndical », pour
la synthèse, le résumé et la fusion. En base et à l'écran, rien ne change ; le texte écrit
par la personne part tel quel.

Le signataire dit qui a envoyé ou transféré. L'auteur d'un message transféré n'est dans
aucune colonne : son nom se cherche parmi le cabinet du syndic et les comptes, et qui n'y
est pas est « un correspondant extérieur ».
"""

from __future__ import annotations

from collections.abc import Callable

from sqlmodel import Session, select

from app.models.core import Utilisateur
from app.models.gouvernance import MembreSyndic
from app.utils.courriel_pieces_jointes import PIECES_SEULES
from app.utils.entete_courriel import (
    AUTEUR_SUPPRIME,
    TRANSFEREUR_SUPPRIME,
    Entete,
    cle_du_nom,
    reecrire,
)
from app.utils.noms import nom_affiche

EXTERIEUR = "un correspondant extérieur"
SYNDIC = "le syndic"


def _de(role: str) -> str:
    """« Mail reçu de » suivi d'un rôle : « du syndic », « d'un résident », « de l'… »."""
    if role.startswith("le "):
        return f"du {role[3:]}"
    return f"d'{role}" if role.startswith("un ") else f"de {role}"


class Correspondants:
    """Le rôle de qui est nommé. La table des noms se lit une fois, et seulement s'il le faut."""

    def __init__(self, session: Session, role_du_compte: Callable[[Utilisateur], str]):
        self._session = session
        self._role_du_compte = role_du_compte
        self._cabinet: set[str] | None = None
        self._comptes: dict[str, int] = {}

    def _lire_les_noms(self) -> None:
        if self._cabinet is not None:
            return
        cabinet = self._session.exec(select(MembreSyndic.prenom, MembreSyndic.nom)).all()
        self._cabinet = {cle_du_nom(nom_affiche(p, n)) for p, n in cabinet} - {""}
        comptes = self._session.exec(
            select(Utilisateur.id, Utilisateur.prenom, Utilisateur.nom)
        ).all()
        self._comptes = {cle_du_nom(nom_affiche(p, n)): i for i, p, n in comptes}
        self._comptes.pop("", None)

    def role_du_nom(self, nom: str) -> str:
        if nom in (AUTEUR_SUPPRIME, TRANSFEREUR_SUPPRIME):
            return TRANSFEREUR_SUPPRIME
        self._lire_les_noms()
        cle = cle_du_nom(nom)
        if cle in self._cabinet:
            return SYNDIC
        compte = self._comptes.get(cle)
        if compte is None:
            return EXTERIEUR
        return self._role_du_compte(self._session.get(Utilisateur, compte))

    def par_leur_role(
        self, html: str | None, signataire: str, *, auteur_du_transfere: str | None = None
    ) -> str:
        """Le texte, chaque ligne d'en-tête par rôle.

        `signataire` : le rôle de qui signe la Suite ou le dossier. Il vaut pour le message
        qui l'ouvre ; ceux qu'une fusion y a recopiés, sous un titre, se cherchent par leur
        nom. `auteur_du_transfere` : l'auteur du message transféré, quand il est connu.
        """
        html = html or ""

        def remplacer(e: Entete) -> tuple[str, str]:
            sien = "<strong>" not in e.avant
            if sien and e.par is None and PIECES_SEULES not in html:
                auteur = signataire
            else:
                auteur = (sien and auteur_du_transfere) or self.role_du_nom(e.nom)
            par = signataire if sien else self.role_du_nom(e.par or "")
            return _de(auteur), par

        return reecrire(html, remplacer)


__all__ = ["Correspondants"]

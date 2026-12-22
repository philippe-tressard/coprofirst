"""Ce que le site écrit au ticket — en champs typés, composés par qui poste (#3734).

Trois écrits, et seulement eux : la réponse de l'auteur, la clôture faute de réponse, la
décision sur un reclassement. Le dialogue (`dialogue._sortants`) et le reclassement
(`reclassement.relayer_decisions`) en construisent un `Sortant` ; le texte posté se
compose par `ecrire_sortant`, à la référence — en processus pour elle-même, au relais
(`registre/relais_signalements.py`) pour une réplique. Une réplique ne choisit donc
jamais le texte d'un commentaire que l'App GitHub signe : la réponse de l'auteur part en
bloc sous `contrat.ENTETE_REPONSE`, et les autres phrases sont celles de ce module.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.remontees_bug import captures, contrat

REPONSE, CLOTURE_SANS_REPONSE, DECISION = "reponse", "cloture_sans_reponse", "decision"

ACCEPTE, REFUSE, RECLASSE_SUR_LE_SITE = (
    "reclassement_accepte",
    "reclassement_refuse",
    "reclasse_sur_le_site",
)
#: Ce que le relais dit au ticket, une fois la décision prise — des phrases du code.
AU_TICKET = {
    ACCEPTE: "L'auteur a accepté le reclassement en « {categorie} » : le dossier suit son "
    "cours sur le site, il ne relève plus de l'éditeur.",
    REFUSE: "L'auteur a gardé son dossier privé : il est clos sur le site.",
    RECLASSE_SUR_LE_SITE: "Le dossier a changé de catégorie sur le site (« {categorie} ») : "
    "il ne relève plus de l'éditeur.",
}
#: Un code de catégorie (`CategorieTicket`), ou « ? » quand le dossier a disparu.
_CATEGORIE = re.compile(r"^([a-z_]{1,40}|\?)$")


class Sortant(BaseModel):
    """Un écrit du site au ticket — chaque champ fermé, sauf le texte de l'auteur."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["reponse", "cloture_sans_reponse", "decision"]
    texte: str = Field(default="", max_length=contrat.MESSAGE_MAX + 40)
    etat_images: str = ""
    images: str = Field(default="", max_length=contrat.DESCRIPTION_MAX + 40)
    jours: int = Field(default=0, ge=0, le=365)
    decision: str = ""
    categorie: str = ""

    @field_validator("etat_images")
    @classmethod
    def _etat_connu(cls, valeur: str) -> str:
        if valeur and valeur not in captures.ETATS:
            raise ValueError("état des images inconnu")
        return valeur

    @field_validator("decision")
    @classmethod
    def _decision_connue(cls, valeur: str) -> str:
        if valeur and valeur not in AU_TICKET:
            raise ValueError("décision inconnue")
        return valeur

    @field_validator("categorie")
    @classmethod
    def _categorie_code(cls, valeur: str) -> str:
        if valeur and not _CATEGORIE.match(valeur):
            raise ValueError("catégorie mal formée")
        return valeur


def reponse(texte: str, etat_images: str = "", images: str = "") -> Sortant:
    """La réponse de l'auteur, et l'état de ses images s'il en a joint."""
    return Sortant(
        type=REPONSE,
        texte=contrat.plafonner(texte, contrat.MESSAGE_MAX),
        etat_images=etat_images,
        images=contrat.plafonner(images, contrat.DESCRIPTION_MAX),
    )


def cloture_sans_reponse(jours: int) -> Sortant:
    """La question restée sans réponse `jours` jours : le ticket se clôt."""
    return Sortant(type=CLOTURE_SANS_REPONSE, jours=jours)


def decision(type_: str, categorie: str) -> Sortant:
    """La décision prise sur le site à propos d'un reclassement."""
    return Sortant(type=DECISION, decision=type_, categorie=categorie)


def ecrire_sortant(sortant: Sortant) -> str:
    """PURE. Le commentaire que porte cet écrit — composé ici, jamais reçu tel quel."""
    if sortant.type == REPONSE:
        return contrat.corps_de_reponse(sortant.texte, sortant.etat_images, sortant.images)
    if sortant.type == CLOTURE_SANS_REPONSE:
        return f"Clos faute de réponse de l'auteur ({sortant.jours} jours)."
    if not sortant.decision:
        raise ValueError("décision absente")
    return AU_TICKET[sortant.decision].format(categorie=sortant.categorie or "?")


__all__ = [
    "ACCEPTE",
    "AU_TICKET",
    "CLOTURE_SANS_REPONSE",
    "DECISION",
    "RECLASSE_SUR_LE_SITE",
    "REFUSE",
    "REPONSE",
    "Sortant",
    "cloture_sans_reponse",
    "decision",
    "ecrire_sortant",
    "reponse",
]

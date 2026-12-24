"""Les signes d'un niveau : le matériel incendie, les bacs de tri, la sortie du parking (#3999).

Un signe est un POINT du dessin, pas une zone : il ne porte ni lot ni surface, et aucun contrôle
de cohérence ne le regarde. Il sert à s'orienter et à se mettre en sécurité : il se montre donc à
tous, dans « Mes lots » compris, là où le nom d'un local technique se tait.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel

from app.models.plan import NatureSigne
from app.utils import messages_api

LIBELLES_SIGNE = {
    NatureSigne.extincteur: "Extincteur",
    NatureSigne.bac_sable: "Bac à sable",
    NatureSigne.plan_incendie: "Plan incendie",
    NatureSigne.bacs_tri: "Bacs de tri",
    NatureSigne.sortie_parking: "Sortie du parking",
}
#: Ce qu'on écrit à côté du pictogramme ; les autres se lisent dans la légende.
TEXTES_SIGNE = {NatureSigne.sortie_parking: "Sortie"}
#: Les signes qui montrent une direction ; pour les autres, l'angle est sans objet.
SIGNES_ORIENTES = (NatureSigne.sortie_parking,)

#: Vers où pointe un signe, en degrés, dans le sens des aiguilles d'une montre : 0 vers le haut.
AngleSigne = Literal[0, 90, 180, 270]


class SigneChoix(BaseModel):
    """Un signe nommé : l'entrée de la légende, et ce que l'éditeur propose de poser."""

    nature: NatureSigne
    libelle: str
    #: Ce qu'on écrit à côté : « Sortie ».
    texte: str = ""
    #: Il montre une direction, que l'éditeur demande.
    oriente: bool = False


class SignePlan(BaseModel):
    nature: NatureSigne
    point: tuple[float, float]
    angle: AngleSigne = 0
    libelle: str
    texte: str = ""


def _choix(nature: NatureSigne, langue: str) -> SigneChoix:
    texte = TEXTES_SIGNE.get(nature)
    return SigneChoix(
        nature=nature,
        libelle=messages_api.texte(LIBELLES_SIGNE[nature], langue),
        texte=messages_api.texte(texte, langue) if texte else "",
        oriente=nature in SIGNES_ORIENTES,
    )


def signes_a_poser(langue: str) -> list[SigneChoix]:
    return [_choix(n, langue) for n in NatureSigne]


def lire_signes(texte: str, langue: str) -> list[SignePlan]:
    """Les signes d'un niveau, tels qu'il les garde (`PlanNiveau.signes`)."""
    noms = {c.nature.value: c for c in signes_a_poser(langue)}
    return [
        SignePlan(**signe, libelle=noms[signe["nature"]].libelle, texte=noms[signe["nature"]].texte)
        for signe in json.loads(texte or "[]")
    ]


def legende_des_signes(signes: list[SignePlan], langue: str) -> list[SigneChoix]:
    """Une entrée par nature présente, dans l'ordre où elles se proposent."""
    presentes = {s.nature for s in signes}
    return [c for c in signes_a_poser(langue) if c.nature in presentes]

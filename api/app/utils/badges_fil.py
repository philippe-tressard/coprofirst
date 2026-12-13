"""Les badges d'une carte du fil : leur texte dans la langue du lecteur, et leur teinte (#3325).

Les collecteurs du fil (`routers/flux/`) posent leurs badges en FRANÇAIS, la langue
source ; le point d'assemblage (`routers/flux/__init__.py`) les sert par `servir`,
une fois pour toutes les rubriques :

- le **texte** dans la langue du lecteur (`messages_api.texte`) — `badges`, que les
  apps lisent déjà en liste de chaînes, garde sa forme ;
- la **teinte** calculée ici, sur le texte français, avant toute traduction : le site
  la lit (`etiquettes`) au lieu de comparer un texte qui, servi en anglais, ne
  ressemblerait plus à rien. C'était `badgeClass` (`front/src/lib/flux.ts`), dont
  `teinte_badge` reprend la règle à l'identique.

Un badge qui porte une donnée (le numéro d'une affaire, la catégorie d'une question de
la FAQ, saisie par la copropriété) n'a pas d'anglais : `texte` le rend tel quel.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from app.utils import messages_api
from app.utils.langue import LANGUE_PAR_DEFAUT

if TYPE_CHECKING:
    from app.routers.flux.schemas import FluxItem

#: Les teintes d'un badge — les classes `.badge-*` des feuilles du site (`Badge.svelte`).
Teinte = Literal[
    "badge-green", "badge-red", "badge-orange", "badge-gray", "badge-purple", "badge-blue"
]

#: Le statut d'une petite annonce, en badge.
LIBELLES_BADGE_ANNONCE: dict[str, str] = {
    "disponible": "Disponible",
    "reserve": "Réservé",
    "vendu": "Vendu",
}
#: Le statut d'une idée, en badge.
LIBELLES_BADGE_IDEE: dict[str, str] = {
    "ouverte": "Ouverte",
    "retenue": "Retenue",
    "rejetee": "Rejetée",
    "realisee": "Réalisée",
}
#: Les autres badges que le fil écrit — la seule liste : un collecteur n'en écrit pas
#: un en dur (🔒 `test_badges_fil.py`).
LIBELLES_BADGE_FIL: dict[str, str] = {
    "en_cours": "En cours",
    "cloture": "Clôturé",
    "diagnostic": "Diagnostic",
    "urgent": "urgent",
    "epingle": "📌 Épinglé",
    "urgente": "🔴 Urgent",
    "confidentiel": "🔒 Confidentiel",
}


class EtiquetteFil(BaseModel):
    """Un badge servi : son texte dans la langue du lecteur, sa teinte."""

    texte: str
    teinte: Teinte


def teinte_badge(type_carte: str, badge: str) -> Teinte:
    """PURE. La teinte d'un badge, lue sur son texte FRANÇAIS (la langue source)."""
    b = badge.lower()
    if "résolu" in b or "réalisé" in b or "accepté" in b:
        return "badge-green"
    if "urgent" in b or "refusé" in b:
        return "badge-red"
    if "en cours" in b or "en attente" in b or b == "panne":
        return "badge-orange"
    if "clôturé" in b or b.startswith("#"):
        return "badge-gray"
    if type_carte == "sondage_ouvert":
        return "badge-purple"
    return "badge-blue"


def servir(item: FluxItem, langue: str = LANGUE_PAR_DEFAUT) -> None:
    """Pose sur `item` ses badges dans la langue, et leurs étiquettes teintées.

    Une fois par carte, au point d'assemblage : la teinte se lit sur le texte FRANÇAIS,
    qu'un second appel trouverait déjà traduit."""
    item.etiquettes = [
        EtiquetteFil(texte=messages_api.texte(b, langue), teinte=teinte_badge(item.type, b))
        for b in item.badges
    ]
    item.badges = [e.texte for e in item.etiquettes]


__all__ = [
    "LIBELLES_BADGE_ANNONCE",
    "LIBELLES_BADGE_FIL",
    "LIBELLES_BADGE_IDEE",
    "EtiquetteFil",
    "Teinte",
    "servir",
    "teinte_badge",
]

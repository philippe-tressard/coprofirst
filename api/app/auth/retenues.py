"""Ce qu'une portée d'appareil ne reçoit pas d'une réponse (#3390) — la forme, et son application.

QUI ne reçoit pas QUOI est une ligne de la table (`jetons_appareil.PORTEES`, `Portee.retenues`) ;
ici, seulement comment une réponse se lit moins ce qu'elle retient. 🔒 `test_retenues_appareil.py`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Callable

#: Posée par la carte d'une question au règlement (`routers/flux/reglement`) : c'est le lecteur
#: qui l'a posée.
CLE_QUESTION_DU_LECTEUR = "question_du_lecteur"


@dataclass(frozen=True)
class Retenue:
    """Les champs d'une réponse qu'une portée ne reçoit pas (#3390).

    Un chemin nomme une clé de l'objet servi ; `a[].b` descend dans chaque élément de la
    liste `a`, `[].b` dans chaque élément d'une réponse en liste. `nuls` : la clé reste, à
    `None` — l'app la lit, et sa valeur ne dit rien du compte. `absents` : la clé part — vide,
    elle dirait « aucun ». Un schéma de réponse qui donne un défaut à la clé la sert alors à
    ce défaut (`IdeeRead.mon_vote` → `False`, `reponses` → `[]`) : ne pas la déclarer nulle,
    sa validation refuserait `None`. `elements` : par liste de la réponse, la question « cet
    élément se retient-il ? » — il part entier.
    """

    nuls: frozenset[str] = frozenset()
    absents: frozenset[str] = frozenset()
    elements: Mapping[str, Callable[[dict], bool]] = field(default_factory=dict)


def question_d_un_autre(carte: dict) -> bool:
    """La question au règlement qu'une AUTRE personne a posée. Une carte qui ne dit pas de qui
    elle vient se retient : défaut fermé."""
    return carte.get("type") == "question_reglement" and not (carte.get("meta") or {}).get(
        CLE_QUESTION_DU_LECTEUR
    )


def _poser(corps: Any, chemin: list[str], absent: bool) -> None:
    """Retire (ou met à `None`) la clé que nomme `chemin` — `a[]` : chaque élément de `a` ;
    `[]` en tête : chaque élément de la réponse en liste."""
    tete, *reste = chemin
    if tete == "[]":
        for element in corps if isinstance(corps, list) and reste else ():
            _poser(element, reste, absent)
        return
    cle = tete.removesuffix("[]")
    if not isinstance(corps, dict) or cle not in corps:
        return
    if not reste:
        if absent:
            del corps[cle]
        else:
            corps[cle] = None
        return
    for element in corps[cle] if tete.endswith("[]") else [corps[cle]]:
        _poser(element, reste, absent)


def projeter(r: Retenue, corps: dict | list) -> dict | list:
    """La réponse `corps`, moins la retenue `r` — modifiée sur place, et rendue."""
    for liste, retenu in r.elements.items():
        if isinstance(corps, dict) and isinstance(corps.get(liste), list):
            corps[liste] = [e for e in corps[liste] if not retenu(e)]
    for chemin in r.nuls:
        _poser(corps, chemin.split("."), absent=False)
    for chemin in r.absents:
        _poser(corps, chemin.split("."), absent=True)
    return corps


__all__ = ["CLE_QUESTION_DU_LECTEUR", "Retenue", "projeter", "question_d_un_autre"]

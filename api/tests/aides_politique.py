"""Lire un texte légal comme il se lit à l'écran (#4129, #4130)."""

from __future__ import annotations

import re


def texte_lu(html: str) -> str:
    """Le texte sans ses balises, l'espace insécable rendue simple."""
    return re.sub(r"<[^>]+>", "", html).replace("\xa0", " ")


def puces_lues(html: str) -> list[str]:
    """Le texte de chaque puce et de chaque paragraphe, comme il se lit."""
    blocs = re.split(r"</?(?:li|p|ul|h2)[^>]*>", html)
    return [texte_lu(b).strip() for b in blocs]

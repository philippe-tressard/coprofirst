"""Lire un texte légal comme il se lit à l'écran (#4129, #4130)."""

from __future__ import annotations

import re


def puces_lues(html: str) -> list[str]:
    """Le texte de chaque puce et de chaque paragraphe, comme il se lit."""
    blocs = re.split(r"</?(?:li|p|ul|h2)[^>]*>", html)
    return [re.sub(r"<[^>]+>", "", b).replace("\xa0", " ").strip() for b in blocs]

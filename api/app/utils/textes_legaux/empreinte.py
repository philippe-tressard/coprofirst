"""L'empreinte d'un texte légal : ce qui dit qu'il n'a pas changé depuis qu'on l'a relu.

Deux relectures la gardent : celle de l'administrateur de la copropriété (`relecture`)
et celle d'un juriste sur une traduction du gabarit (`traductions`, #3303).
"""

from __future__ import annotations

import hashlib


def empreinte(texte: str) -> str:
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()

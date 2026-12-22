"""Le tri NATUREL d'un libellé : « 2 » avant « 10 », « 5 & 6 » avant « 7 ».

## Pourquoi ce module (22/12/2026, #3903)

Il était écrit deux fois : privé dans `schema_coupe` (`_cle_naturelle`, les portes et les
bâtiments du plan des lots) et dans `lot_des_imports` (`_cle_numero`, le premier parking
d'un copropriétaire). L'export du parc d'accès en demandait une troisième, pour ranger ses
lignes par bâtiment : le numéro d'un bâtiment est une CHAÎNE (« 1 », « 10 », « A »), et un
tri de chaînes rangerait « 10 » avant « 2 ».
"""

from __future__ import annotations

import re
from typing import Optional


def cle_naturelle(texte: Optional[str]) -> tuple:
    """La clé de tri : les nombres se comparent comme des nombres, le reste sans casse.

    Les nombres passent avant les lettres à rang égal ; `None` et la chaîne vide donnent
    la clé vide, qui précède toutes les autres — à l'appelant de les mettre après s'il le
    veut.
    """
    morceaux = re.split(r"(\d+)", (texte or "").strip())
    return tuple((0, int(m), "") if m.isdigit() else (1, 0, m.casefold()) for m in morceaux if m)


__all__ = ["cle_naturelle"]

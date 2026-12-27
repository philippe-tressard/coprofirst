"""Une marque unique, sans aucun chiffre — pour une adresse, un numéro, un titre (#4206).

Le 27/12/2026, `main` a rougi sans raison : un test exige que le lot voisin, « 902 », ne
figure nulle part dans la fiche d'une personne, et l'adresse tirée au hasard ce jour-là,
`resident-41290245@exemple.test`, le contenait. L'exigence est la bonne — un numéro de
voisin ne doit paraître nulle part — ; c'est la donnée d'essai qui parlait pour lui.

Une marque ne porte donc ni chiffre (aucun numéro de lot, d'étage ou de place n'y naît) ni
voyelle (aucun mot non plus). 🔒 `test_aides_de_tests_source_unique.py` refuse la coupe
d'hexadécimal au hasard écrite ailleurs.
"""

from __future__ import annotations

import uuid

_CONSONNES = str.maketrans("0123456789abcdef", "bcdfghjklmnpqrst")


def marque_unique(longueur: int = 8) -> str:
    """`longueur` consonnes au hasard : autant de valeurs distinctes que l'hexadécimal."""
    return uuid.uuid4().hex[:longueur].translate(_CONSONNES)

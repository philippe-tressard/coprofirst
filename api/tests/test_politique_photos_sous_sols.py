"""La politique dit des photos des sous-sols la phrase acceptée, mot pour mot (#3856).

Gardée au retrait du test de la migration 0410, livrée en v4.38.0 : la migration ne rejoue
plus, la phrase reste.
"""

from __future__ import annotations

import re

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_photos import PHOTOS_SOUS_SOLS

#: Le texte accepté par Philippe le 24/12/2026 (ticket #3856) : le changer est sa décision.
ACCEPTE = (
    "Photos des sous-sols : le conseil syndical peut déposer des photos des sous-sols et de "
    "leurs places sur le plan des lots. Seuls le conseil syndical et l'administration les "
    "voient. Elles sont prises en évitant les plaques d'immatriculation et les personnes, mais "
    "ne sont pas floutées. Elles sont conservées jusqu'à leur retrait par le conseil syndical, "
    "qui supprime le fichier. Vous pouvez demander le retrait d'une photo où figure votre "
    "véhicule ou votre personne en écrivant à l'adresse indiquée au point 1."
)


def test_la_phrase_est_celle_acceptee():
    assert re.sub(r"<[^>]+>", "", PHOTOS_SOUS_SOLS).replace("\xa0", " ") == ACCEPTE
    assert PHOTOS_SOUS_SOLS in DEFAULT_LEGAL["politique_confidentialite"]

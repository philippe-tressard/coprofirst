"""La politique dit que le message de bienvenue part au groupe pour tout arrivant (#4342).

La phrase est celle que Philippe a acceptée le 29/12/2026 : elle se sert telle quelle, dans les
deux langues. Elle promet qu'on peut s'y opposer : la case du conseil se décoche.
"""

from __future__ import annotations

import re

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_destinataires import (
    ANNONCE_ARRIVEE_DU_CONSEIL,
    BIENVENUE_AU_GROUPE,
)
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN

CLE = "politique_confidentialite"

#: Les changer est la décision de Philippe (ticket #4342).
PHRASE = (
    "Le conseil syndical peut la publier pour un nouveau locataire, même sans compte (nom et "
    "bâtiment seulement). À votre arrivée, il peut aussi envoyer un message de bienvenue au "
    "groupe de messagerie de la résidence (nom et bâtiment seulement), sauf si vous lui "
    "demandez de ne pas le faire."
)
PHRASE_EN = (
    "The co-owners' council may publish it for a new tenant, even without an account (name and "
    "block only). When you arrive, it may also send a welcome message to the residence's "
    "messaging group (name and block only), unless you ask it not to."
)


def _lu(texte: str) -> str:
    return re.sub(r"<[^>]+>", "", texte).replace("\xa0", " ")


def test_la_phrase_acceptee_est_servie_une_fois_dans_les_deux_langues():
    assert _lu(DEFAULT_LEGAL[CLE]).count(PHRASE) == 1
    assert _lu(DEFAULT_LEGAL_EN[CLE]).count(PHRASE_EN) == 1


def test_la_migration_part_du_texte_que_la_0400_a_ecrit():
    """La base porte ce que la 0400 y a posé : l'ancre de la 0446 doit s'y trouver une fois."""
    avant, _apres = BIENVENUE_AU_GROUPE
    assert ANNONCE_ARRIVEE_DU_CONSEIL.count(avant) == 1
    assert avant not in DEFAULT_LEGAL[CLE]

"""La politique dit que l'alerte d'un dossier urgent part aussi vers un téléphone (#4325).

La phrase est celle que Philippe accepte : elle se sert telle quelle, dans les deux langues, et
dit les mêmes destinataires que le code (`destinataires.conseil_et_syndic`).
"""

from __future__ import annotations

import re

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.seed.contenus_legaux_notifications import ALERTE_DOSSIER, ALERTE_DOSSIER_EN

CLE = "politique_confidentialite"

#: Les changer est la décision de Philippe (ticket #4325).
PHRASE = (
    "Seules partent vers votre téléphone l'alerte d'une actualité marquée urgente (fuite, "
    "ascenseur bloqué) et, pour les membres du conseil syndical, l'administrateur et le syndic, "
    "l'alerte d'un dossier urgent ; tout autre avis reste dans l'application."
)
PHRASE_EN = (
    "Only these alerts go to your phone: the alert for a news item marked urgent (leak, lift "
    "stuck) and, for members of the co-owners' council, the administrator and the managing "
    "agent, the alert for an urgent case; any other notice stays in the application."
)


def _lu(texte: str) -> str:
    return re.sub(r"<[^>]+>", "", texte).replace("\xa0", " ")


def test_la_phrase_est_servie_une_fois_et_remplace_l_ancienne():
    assert _lu(DEFAULT_LEGAL[CLE]).count(PHRASE) == 1
    ((avant, _),) = ALERTE_DOSSIER
    assert avant not in DEFAULT_LEGAL[CLE]
    assert "Seule l'alerte" not in _lu(DEFAULT_LEGAL[CLE])


def test_l_anglais_dit_la_meme_chose():
    assert _lu(ALERTE_DOSSIER_EN) == PHRASE_EN
    assert _lu(DEFAULT_LEGAL_EN[CLE]).count(PHRASE_EN) == 1

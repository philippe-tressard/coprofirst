"""La politique dit, mot pour mot, que le téléphone lit lui-même l'alerte (#4053).

Le texte accepté se sert tel quel, et sa durée est celle du jeton.
"""

from __future__ import annotations

import re

from app.auth.jetons_appareil import PORTEES
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_notifications import CONSERVATION_ACCES_ALERTE

CLE = "politique_confidentialite"

#: Les textes acceptés par Philippe le 25/12/2026 (ticket #4053) : les changer est sa décision.
ACCEPTES = (
    "ni le contenu de l'avis, que l'application lit ensuite sur ce site. Pour afficher le titre "
    "et les premières lignes de l'alerte dans la notification, l'application les lit elle-même "
    "sur ce site, sans passer par Apple, Google ni CoproFirst, au moyen d'un accès propre à "
    "votre téléphone qui n'ouvre que la dernière alerte. Selon les réglages d'aperçu de votre "
    "téléphone, ces lignes peuvent apparaître sur l'écran verrouillé.",
    "sans que l'application l'ait renouvelé. L'accès qui permet au téléphone de lire la dernière "
    "alerte disparaît avec cet enregistrement, et au plus tard 60 jours après sa création.",
)


def _lu(texte: str) -> str:
    return re.sub(r"<[^>]+>", "", texte).replace("\xa0", " ").replace("&nbsp;", " ")


def test_les_passages_sont_ceux_acceptes():
    lu = _lu(DEFAULT_LEGAL[CLE])
    for accepte in ACCEPTES:
        assert lu.count(accepte) == 1


def test_la_duree_annoncee_est_celle_du_jeton():
    assert f"{PORTEES['avertissement'].duree.days}\xa0jours" in CONSERVATION_ACCES_ALERTE

"""Le fichier envoyé que rien ne cite, dans la politique (#4233, migration 0447).

La phrase est celle que Philippe a acceptée le 30/12/2026, mot pour mot. Elle annonce ce que
fait `utils/effacement_non_rattaches`, qui ne passe que sur la résidence de référence : ailleurs,
elle promettrait une durée que rien n'applique. Le gabarit du produit ne la porte donc PAS ; la
migration 0447 la pose dans le texte servi par la référence, et là seulement.

Si l'effacement s'étend aux autres installations, elle entre au gabarit dans le même lot.
🔒 `tests/test_politique_fichiers_non_rattaches.py`.
"""

from __future__ import annotations

from app.seed.contenus_legaux_conservation_donnees import CONSERVATION_DONNEES
from app.utils.dates_fr import duree_conservation
from app.utils.fichiers_non_rattaches import AGE_JOURS
from app.utils.langue import LANGUE_PAR_DEFAUT

FICHIER_NON_RATTACHE = (
    "<li>Fichier envoyé et jamais rattaché à une publication, une demande ou un document\xa0: "
    f"supprimé après {duree_conservation(AGE_JOURS, chr(160), LANGUE_PAR_DEFAUT)}.</li>"
)

#: La puce qui la précède : la dernière de « 5. Durée de conservation ».
AVANT_FICHIER_NON_RATTACHE = "<li>" + CONSERVATION_DONNEES.rsplit("<li>", 1)[1]

__all__ = ["AVANT_FICHIER_NON_RATTACHE", "FICHIER_NON_RATTACHE"]

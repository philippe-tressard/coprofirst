"""Les modèles de courriel en anglais, fournis par le produit (#3298).

Le français vit en base (`modele_email`) et dans `seed/emails` ; l'anglais vit ICI, dans
le code, et nulle part en base : `utils/email/langue_envoi` dit pourquoi, et quand il est
servi. Chaque famille porte, pour chaque code français, `(objet, corps)` — mêmes variables
Jinja, même mise en forme (🔒 `test_courriels_anglais.py`).
"""

from app.seed.emails.en.comptes import MODELES as _COMPTES
from app.seed.emails.en.exploitation import MODELES as _EXPLOITATION
from app.seed.emails.en.tickets import MODELES as _TICKETS
from app.seed.emails.en.vie_collective import MODELES as _VIE_COLLECTIVE

#: code → (objet, corps HTML), en anglais.
MODELES_EN: dict[str, tuple[str, str]] = {
    **_COMPTES,
    **_TICKETS,
    **_VIE_COLLECTIVE,
    **_EXPLOITATION,
}

"""« Non » veut dire « compté de façon anonyme », dans la politique de confidentialité (#4287).

Décidé par Philippe le 28/12/2026. Les vues de qui refuse se comptent par jour, sans son compte
(`utils/mesure_anonyme`) : base de l'intérêt légitime (art. 6-1-f). `PASSAGES` porte les
remplacements de la migration 0439, chacun s'il est resté identique dans le texte servi.
`contenus_legaux_accord` reste tel quel : la migration 0435 le lit.

⚠️ **Projet, non relu par un juriste** (`standards/14`).
"""

from app.seed import contenus_legaux_accord as accord

_REFUS_AVANT = (
    "Si vous refusez, rien n'est plus enregistré et ce qui était rattaché à votre compte "
    "est effacé\xa0; sinon, ce qui"
)
_REFUS = (
    "Si vous refusez, ce qui était rattaché à votre compte est effacé et vos visites sont "
    "seulement comptées par jour, sans lien avec votre compte\xa0: les pages consultées et, "
    "séparément, le type de profil, le bâtiment, le type d'appareil et l'accès utilisé. Aucun "
    "chiffre inférieur à 5 n'est affiché, ni aucun chiffre d'un profil ou d'un bâtiment qui "
    "réunit moins de 5 comptes. Si vous acceptez, ce qui"
)
_BASE_AVANT = (
    "à savoir quels écrans servent et lesquels fonctionnent mal\xa0; votre refus l'arrête aussi."
)
_BASE = "à savoir quels écrans servent, lesquels fonctionnent mal et quels publics le site atteint."

#: Ce que les seeds emploient.
COLLECTE = accord.COLLECTE.replace(_REFUS_AVANT, _REFUS)
BASE_GABARIT = accord.BASE_GABARIT.replace(_BASE_AVANT, _BASE)

#: (avant, après) : les passages de la politique, communs au gabarit et à 5hostachy.fr.
PASSAGES = (
    (_REFUS_AVANT, _REFUS),
    (_BASE_AVANT, _BASE),
    (
        "que personne ne signale. Votre refus de la mesure d'audience les coupe aussi.",
        "que personne ne signale.",
    ),
    (
        "quels écrans sont lents. Votre refus de la mesure d'audience les coupe aussi.",
        "quels écrans sont lents.",
    ),
    (
        "qui découragent. Votre refus de la mesure d'audience le coupe aussi.",
        "qui découragent.",
    ),
    (
        "et l'application sont utilisés. Votre refus de la mesure d'audience les coupe aussi.",
        "et l'application sont utilisés. En cas de refus, ils sont seulement comptés par jour, "
        "sans lien avec votre compte ni avec la page.",
    ),
    (
        "La mesure d'audience se refuse depuis votre profil, sans raison à donner.",
        "Le rattachement à votre compte se refuse depuis votre profil, sans raison à donner.",
    ),
)

#: L'anglais, lu par `contenus_legaux_en`.
COLLECTE_EN = accord.COLLECTE_EN.replace(
    "If you refuse, nothing more is recorded and what was linked to your account is erased; "
    "otherwise, what",
    "If you refuse, what was linked to your account is erased and your visits are only counted "
    "per day, without being linked to your account: the pages viewed and, separately, the type "
    "of profile, the building, the type of device and the access used. No figure below 5 is "
    "shown, nor any figure for a profile or a building with fewer than 5 accounts. If you agree, what",
)
BASE_EN = accord.BASE_EN.replace(
    "in knowing which screens are used and which ones work badly; your refusal stops that too.",
    "in knowing which screens are used, which ones work badly and which groups of residents the "
    "site reaches.",
)

__all__ = ["BASE_EN", "BASE_GABARIT", "COLLECTE", "COLLECTE_EN", "PASSAGES"]

"""L'accord à la mesure d'audience, dans la politique de confidentialité (#4226).

Une page vue ne porte le compte que s'il a répondu Oui à la question posée à l'ouverture du
site (Philippe, 27/12/2026) : la base légale devient le consentement (art. 6-1-a), pour ce
rattachement seul. Le code qui le tient : `utils/telemetrie_compte`.

Les `*_ANCIEN` sont les passages d'avant, FIGÉS : la migration 0435 les remplace exactement
dans le texte servi, chacun s'il est resté identique.

⚠️ **Projet, à faire relire**, comme les autres rubriques (`standards/14`).
"""

from app.seed.contenus_legaux_bases import COLLECTE as COLLECTE_ANCIEN
from app.seed.contenus_legaux_bases import TELEMETRIE_BASE_LEGALE as BASE_GABARIT_ANCIEN
from app.seed.contenus_legaux_bases import TELEMETRIE_USAGE as USAGE_ANCIEN

#: Dans `contenus_legaux_telemetrie.TELEMETRIE_COLLECTE`.
COLLECTE = (
    "pages et onglets consultés, rattachés à votre compte si vous l'acceptez. La question vous "
    "est posée à l'ouverture du site\xa0; tant que vous n'y avez pas répondu, ils sont comptés "
    "sans lien avec votre compte. Cette mesure montre à l'administration du site quels écrans "
    "servent et, parmi les comptes qui ont accepté, qui utilise le site et lesquels ne viennent "
    "plus. Si vous refusez, rien n'est plus enregistré et ce qui était rattaché à votre compte "
    "est effacé\xa0; sinon, ce qui l'était avant cette question est gardé jusqu'à la fin de sa "
    "durée de conservation. La date de votre réponse est gardée avec votre compte. La mesure "
    "n'alimente"
)

#: La base légale, commune à la ligne du gabarit et à celle de 5hostachy.fr.
_BASE = (
    "base\xa0: votre consentement (art.\xa06-1-a) pour rattacher à votre compte les pages que "
    "vous consultez. Vous le retirez à tout moment depuis votre profil, sans raison à donner. "
    "Pour ce qui est compté sans lien avec votre compte, base\xa0: intérêt légitime "
    "(art.\xa06-1-f) à savoir quels écrans servent et lesquels fonctionnent mal\xa0; votre "
    "refus l'arrête aussi.</li>"
)
BASE_GABARIT = "<li><strong>Mesure d'audience interne</strong> — " + _BASE
USAGE = "<li><strong>Télémétrie d'usage</strong> — " + _BASE

#: Dans `contenus_legaux_telemetrie.TELEMETRIE_DERNIERE_VISITE`.
VISITE_ANCIEN = "Il n'est pas tenu si vous refusez la mesure d'audience, et"
VISITE = "Il n'est tenu que si vous avez accepté la mesure d'audience, et"

#: À la rubrique « Cookies » de 5hostachy.fr ; le gabarit n'a pas cette phrase.
RENVOI_COOKIES_ANCIEN = "rattachée à votre compte, est décrite au point 2"
RENVOI_COOKIES = "rattachée à votre compte si vous l'acceptez, est décrite au point 2"

#: (avant, après) — ce que porte le gabarit, et ce que porte 5hostachy.fr, dont la ligne de la
#: base légale est autre et la rubrique « Cookies » plus longue.
_COMMUNS = ((COLLECTE_ANCIEN, COLLECTE), (VISITE_ANCIEN, VISITE))
PASSAGES_GABARIT = (*_COMMUNS, (BASE_GABARIT_ANCIEN, BASE_GABARIT))
PASSAGES_SITE = (*_COMMUNS, (USAGE_ANCIEN, USAGE), (RENVOI_COOKIES_ANCIEN, RENVOI_COOKIES))

#: L'anglais, lu par `contenus_legaux_en`.
COLLECTE_EN = (
    "pages and tabs viewed, linked to your account if you agree. You are asked when you open "
    "the site; until you have answered, they are counted without being linked to your account. "
    "This measurement shows the site's administration which screens are used and, among the "
    "accounts that agreed, who uses the site and which ones no longer visit. If you refuse, "
    "nothing more is recorded and what was linked to your account is erased; otherwise, what was "
    "linked to it before this question is kept until the end of its retention period. The date of "
    "your answer is kept with your account. The measurement feeds"
)
BASE_EN = (
    "<li><strong>Internal audience measurement</strong> — basis: your consent "
    "(Article\xa06(1)(a)) for linking the pages you view to your account. You can withdraw it at "
    "any time from your profile, without giving a reason. For what is counted without being "
    "linked to your account, basis: legitimate interest (Article\xa06(1)(f)) in knowing which "
    "screens are used and which ones work badly; your refusal stops that too.</li>"
)
VISITE_EN = "It is kept only if you have agreed to audience measurement, and"

__all__ = [
    "BASE_EN",
    "BASE_GABARIT",
    "BASE_GABARIT_ANCIEN",
    "COLLECTE",
    "COLLECTE_ANCIEN",
    "COLLECTE_EN",
    "PASSAGES_GABARIT",
    "PASSAGES_SITE",
    "RENVOI_COOKIES",
    "RENVOI_COOKIES_ANCIEN",
    "USAGE",
    "USAGE_ANCIEN",
    "VISITE",
    "VISITE_ANCIEN",
    "VISITE_EN",
]

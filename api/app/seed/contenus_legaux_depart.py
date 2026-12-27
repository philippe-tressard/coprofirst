"""La fermeture du compte après un départ, dans la politique de confidentialité (#4132).

Mêmes règles que `contenus_legaux_vente` : texte accepté le 26/12/2026, servi mot pour mot, durées
composées des constantes de la tâche et de la purge. Ce qu'il promet : `utils/depart_compte`.
"""

from app.seed.contenus_legaux_arrivee import CONSERVATION_ARRIVEE
from app.utils.depart_compte.regles import DELAI_FERMETURE_JOURS
from app.utils.purge_comptes.regles import INACTIVITE_ANS

_ANNEES = {"fr": {2: "deux ans"}, "en": {2: "two years"}}


def _annees(langue: str) -> str:
    return _ANNEES[langue].get(
        INACTIVITE_ANS, f"{INACTIVITE_ANS} {'ans' if langue == 'fr' else 'years'}"
    )


#: « 5. Durée de conservation », après l'arrivée déclarée.
DEPART_DE_LA_RESIDENCE = (
    "<li>Départ de la résidence\xa0: quand la fin de votre bail ou la vente de votre lot est "
    "enregistrée et que plus rien ne vous rattache à la copropriété (ni lot, ni bail en cours, "
    "ni mandat de gestion, ni délégation, ni fonction au conseil syndical, à l'administration "
    "ou au syndic), un message vous prévient. Votre compte est désactivé "
    f"{DELAI_FERMETURE_JOURS} jours après votre départ, ou {DELAI_FERMETURE_JOURS} jours après "
    "ce message s'il est envoyé plus tard. Si le message ne peut pas être envoyé, le compte "
    "reste ouvert et le conseil syndical en est averti. Par exception, le conseil syndical peut "
    "le désactiver plus tôt ou le garder ouvert, en notant pourquoi\xa0; vous pouvez demander "
    "ce motif. Un compte désactivé ne permet plus de se connecter\xa0; il est supprimé "
    f"{_annees('fr')} après sa désactivation.</li>"
)
DEPART_DE_LA_RESIDENCE_EN = (
    "<li>Leaving the residence: when the end of your lease or the sale of your unit is recorded "
    "and nothing links you to the co-owned building any longer (no unit, current lease, "
    "management mandate, delegation, or position on the co-owners' council, in the "
    "administration or with the managing agent), a message tells you so. Your account is "
    f"deactivated {DELAI_FERMETURE_JOURS} days after you leave, or {DELAI_FERMETURE_JOURS} days "
    "after that message if it is sent later. If the message cannot be sent, the account stays "
    "open and the co-owners' council is told. As an exception, the co-owners' council may "
    "deactivate it sooner or keep it open, noting why; you may ask for that reason. A "
    "deactivated account can no longer be used to sign in; it is deleted "
    f"{_annees('en')} after it was deactivated.</li>"
)

#: « 2. Données collectées », dans « Journal de sécurité » : la date que `fermeture` y écrit. Texte
#: accepté le 27/12/2026 ; l'ancre est la phrase qui la précède, posée par la migration 0433.
JAMAIS_SON_ADRESSE = "jamais son adresse ni un mot de passe."
DATE_AU_JOURNAL = (
    " Quand un compte est désactivé après un départ de la résidence, la date de ce départ y "
    "figure aussi."
)
DATE_AU_JOURNAL_EN = (
    " When an account is deactivated after its holder leaves the residence, the date of that "
    "departure is also recorded."
)

#: (passage d'avant, passage servi), sous la forme du gabarit : ce que la migration pose.
PASSAGES_DEPART = ((CONSERVATION_ARRIVEE, CONSERVATION_ARRIVEE + DEPART_DE_LA_RESIDENCE),)

__all__ = [
    "DATE_AU_JOURNAL",
    "DATE_AU_JOURNAL_EN",
    "DEPART_DE_LA_RESIDENCE",
    "DEPART_DE_LA_RESIDENCE_EN",
    "JAMAIS_SON_ADRESSE",
    "PASSAGES_DEPART",
]

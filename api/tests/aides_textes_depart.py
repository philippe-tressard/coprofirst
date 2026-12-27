"""Les textes sur la fermeture du compte après un départ, tels que Philippe les a acceptés
(#4132), le 26/12/2026, puis le 27 pour `JOURNAL`. Les changer est sa décision :
`test_politique_vente.py` compare à eux ce que le site sert.
"""

CONSERVATION = {
    "fr": (
        "Départ de la résidence : quand la fin de votre bail ou la vente de votre lot est "
        "enregistrée et que plus rien ne vous rattache à la copropriété (ni lot, ni bail en "
        "cours, ni mandat de gestion, ni délégation, ni fonction au conseil syndical, à "
        "l'administration ou au syndic), un message vous prévient. Votre compte est désactivé "
        "30 jours après votre départ, ou 30 jours après ce message s'il est envoyé plus tard. "
        "Si le message ne peut pas être envoyé, le compte reste ouvert et le conseil syndical "
        "en est averti. Par exception, le conseil syndical peut le désactiver plus tôt ou le "
        "garder ouvert, en notant pourquoi ; vous pouvez demander ce motif. Un compte désactivé "
        "ne permet plus de se connecter ; il est supprimé deux ans après sa désactivation."
    ),
    "en": (
        "Leaving the residence: when the end of your lease or the sale of your unit is recorded "
        "and nothing links you to the co-owned building any longer (no unit, current lease, "
        "management mandate, delegation, or position on the co-owners' council, in the "
        "administration or with the managing agent), a message tells you so. Your account is "
        "deactivated 30 days after you leave, or 30 days after that message if it is sent later. "
        "If the message cannot be sent, the account stays open and the co-owners' council is "
        "told. As an exception, the co-owners' council may deactivate it sooner or keep it open, "
        "noting why; you may ask for that reason. A deactivated account can no longer be used to "
        "sign in; it is deleted two years after it was deactivated."
    ),
}

#: La phrase, entre celle qui la précède et celle qui la suit.
JOURNAL = {
    "fr": (
        "jamais son adresse ni un mot de passe. Quand un compte est désactivé après un départ de "
        "la résidence, la date de ce départ y figure aussi. Il sert à retrouver l'origine d'un "
        "accès suspect."
    ),
    "en": (
        "never its address or a password. When an account is deactivated after its holder leaves "
        "the residence, the date of that departure is also recorded. It is used to trace the "
        "origin of suspicious access."
    ),
}

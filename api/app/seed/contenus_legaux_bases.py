"""Les bases légales du point 3 et les droits qui en découlent au point 6 (#3303).

« Communication résidents/CS » invoquait l'exécution du contrat (art. 6-1-b). Cette base
suppose un contrat avec la personne elle-même : un locataire n'est pas partie au règlement de
copropriété, et le responsable du traitement n'a de contrat avec aucun résident. L'intérêt
légitime (6-1-f) vaut pour tous ; il se nomme (art. 13-1-d). Le droit d'opposition qui
l'accompagne se présente À PART (art. 21-4) : un paragraphe du point 6, avec l'adresse où
l'exercer. Le site n'a pas de bouton pour cela, hors la mesure d'audience.

Une obligation légale (6-1-c) ne fonde aucune des trois : carnet d'entretien, liste des
copropriétaires et archives pèsent sur le syndic, pas sur qui édite ce site.

Les courriels ont une base par nature d'envoi : ce que `utils/preferences_mail` fait partir
d'office, laisse couper, ou n'envoie qu'à qui a coché la case. La portabilité (art. 20) ne vaut
que pour un traitement fondé sur le consentement ou un contrat : le consentement seul, ici.

Les `*_ANCIEN` sont les lignes d'avant, FIGÉES : la migration 0425 les remplace exactement
dans le texte servi, chacune si elle est restée identique.

⚠️ **Projet, à faire relire**, comme les autres rubriques (`standards/14`).
"""

GESTION_ANCIEN = (
    "<li><strong>Gestion de la copropriété</strong> — base\xa0: "
    "intérêt légitime (art.\xa06-1-f).</li>"
)
GESTION = (
    "<li><strong>Gestion de la copropriété</strong> — base\xa0: "
    "intérêt légitime (art.\xa06-1-f) à organiser la vie de la résidence, à suivre l'entretien "
    "de l'immeuble, et à connaître les occupants des lots et les détenteurs de badges et de "
    "télécommandes.</li>"
)

SECURITE_ANCIEN = (
    "<li><strong>Authentification et sécurité</strong> — "
    "base\xa0: intérêt légitime (art.\xa06-1-f).</li>"
)
SECURITE = (
    "<li><strong>Authentification et sécurité</strong> — "
    "base\xa0: intérêt légitime (art.\xa06-1-f) à réserver le site aux personnes autorisées et à "
    "protéger les données contre les intrusions et les pertes.</li>"
)

COMMUNICATION_ANCIEN = (
    "<li><strong>Communication résidents/CS</strong> — "
    "base\xa0: exécution du contrat (art.\xa06-1-b).</li>"
)
COMMUNICATION = (
    "<li><strong>Communication entre les résidents et avec le conseil syndical</strong> — "
    "base\xa0: intérêt légitime (art.\xa06-1-f) à ce que chacun, copropriétaire ou locataire, "
    "puisse signaler, suivre et discuter ce qui touche à la résidence.</li>"
)

#: L'ancienne ligne des courriels est `contenus_legaux_avis.APRES_EMAILS_TRANSACTIONNELS`.
COURRIELS = (
    "<li><strong>E-mails transactionnels</strong> — ceux qui concernent votre compte (adresse à "
    "confirmer, mot de passe, sécurité, inscription, suppression) partent toujours — base\xa0: "
    "intérêt légitime (art.\xa06-1-f) à vérifier qui accède au site et à prévenir chacun de ce "
    "qui touche son compte. Ceux qui portent sur la vie de la résidence, sur vos dossiers et "
    "sur vos demandes se coupent depuis votre profil, sauf ceux qu'une personne vous adresse "
    "nommément ou que vous recevez au titre du conseil syndical ou du syndic — base\xa0: "
    "intérêt légitime (art.\xa06-1-f) à tenir chacun informé de ce qui le concerne dans la "
    "résidence. Ceux qui ne concernent que d'autres bâtiments que le vôtre ne partent que si "
    "vous cochez la case dans votre profil — base\xa0: consentement (art.\xa06-1-a), que vous "
    "retirez en la décochant.</li>"
)

#: 5hostachy.fr ne porte pas la ligne du gabarit (`TELEMETRIE_BASE_LEGALE`), mais celle-ci.
TELEMETRIE_USAGE_ANCIEN = (
    "<li><strong>Télémétrie d'usage</strong> — base\xa0: intérêt légitime (art.\xa06-1-f). "
    "Droit d'opposition exerçable via le profil utilisateur (opt-out).</li>"
)
TELEMETRIE_USAGE = (
    "<li><strong>Télémétrie d'usage</strong> — base\xa0: intérêt légitime (art.\xa06-1-f) à "
    "savoir quels écrans servent et à qui. "
    "Droit d'opposition exerçable via le profil utilisateur (opt-out).</li>"
)

#: Dans la phrase qui énumère les droits, au point 6.
LISTE_DES_DROITS_ANCIEN = (
    "effacement (art.\xa017), portabilité (art.\xa020), opposition (art.\xa021)"
)
LISTE_DES_DROITS = (
    "effacement (art.\xa017), limitation du traitement (art.\xa018), portabilité "
    "(art.\xa020) des données que vous avez fournies et dont le traitement repose sur votre "
    "consentement, opposition (art.\xa021)"
)

#: Le paragraphe posé à la fin du point 6, sous l'ancre `FIN_DES_DROITS`.
FIN_DES_DROITS = "<strong>CNIL</strong> — www.cnil.fr.</p>"
OPPOSITION = (
    "<p><strong>Droit d'opposition.</strong> Vous pouvez à tout moment, pour une raison tenant à "
    "votre situation particulière, vous opposer à un traitement fondé sur l'intérêt légitime "
    "(art.\xa021)\xa0: écrivez à l'adresse indiquée au point\xa01. Ce traitement cesse alors pour "
    "vous, sauf motif légitime et impérieux que le responsable vous explique, ou si vos données "
    "servent à constater, exercer ou défendre un droit en justice. "
    "La mesure d'audience se refuse depuis votre profil, sans raison à donner.</p>"
)

#: (avant, après), dans l'ordre du texte.
BASES_LEGALES = (
    (GESTION_ANCIEN, GESTION),
    (SECURITE_ANCIEN, SECURITE),
    (COMMUNICATION_ANCIEN, COMMUNICATION),
)

#: L'anglais des trois lignes, lu par `contenus_legaux_en`.
BASES_LEGALES_EN = (
    "<li><strong>Management of the co-owned building</strong> — basis: legitimate interest "
    "(Article\xa06(1)(f)) in organising life in the residence, monitoring the maintenance of the "
    "building, and knowing who occupies the units and who holds the access fobs and car park "
    "remote controls.</li>"
    "<li><strong>Authentication and security</strong> — basis: legitimate interest "
    "(Article\xa06(1)(f)) in restricting the site to authorised persons and protecting the data "
    "against intrusion and loss.</li>"
    "<li><strong>Communication between residents and with the co-owners' council</strong> — "
    "basis: legitimate interest (Article\xa06(1)(f)) in enabling everyone, co-owner or tenant, to "
    "report an issue, and to follow and discuss matters concerning the residence.</li>"
)

OPPOSITION_EN = (
    "<p><strong>Right to object.</strong> You can object at any time, on grounds relating to your "
    "particular situation, to processing based on legitimate interest (Article\xa021): write to "
    "the address given in point\xa01. That processing then stops for you, unless there are "
    "compelling legitimate grounds, which the controller explains to you, or your data is used "
    "to establish, exercise or defend legal claims. Audience measurement can be refused from your "
    "profile, without giving a reason.</p>"
)

COURRIELS_EN = (
    "<li><strong>Transactional e-mails</strong> — those about your account (address to confirm, "
    "password, security, registration, deletion) are always sent — basis: legitimate interest "
    "(Article\xa06(1)(f)) in verifying who accesses the site and in informing everyone of what "
    "affects their account. Those about life in the residence, your cases and your requests can "
    "be turned off from your profile, except those that someone addresses to you personally or "
    "that you receive as a member of the co-owners' council or as managing agent — basis: "
    "legitimate interest (Article\xa06(1)(f)) in keeping everyone informed of what concerns them "
    "in the residence. Those that concern only buildings other than yours are sent only if you "
    "tick the box in your profile — basis: consent (Article\xa06(1)(a)), which you withdraw by "
    "unticking it.</li>"
)

LISTE_DES_DROITS_EN = (
    "erasure (Article\xa017), restriction of processing (Article\xa018), portability "
    "(Article\xa020) of the data you have provided and whose processing is based on your "
    "consent, objection (Article\xa021)"
)

__all__ = [
    "BASES_LEGALES",
    "BASES_LEGALES_EN",
    "COURRIELS",
    "COURRIELS_EN",
    "FIN_DES_DROITS",
    "LISTE_DES_DROITS",
    "LISTE_DES_DROITS_ANCIEN",
    "LISTE_DES_DROITS_EN",
    "OPPOSITION",
    "OPPOSITION_EN",
    "TELEMETRIE_USAGE",
    "TELEMETRIE_USAGE_ANCIEN",
]

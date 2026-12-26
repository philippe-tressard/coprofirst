"""La base légale des trois premières lignes du point 3, et le droit de s'y opposer (#3303).

« Communication résidents/CS » invoquait l'exécution du contrat (art. 6-1-b). Cette base
suppose un contrat avec la personne elle-même : un locataire n'est pas partie au règlement de
copropriété, et le responsable du traitement n'a de contrat avec aucun résident. L'intérêt
légitime (6-1-f) vaut pour tous ; il se nomme (art. 13-1-d). Le droit d'opposition qui
l'accompagne se présente À PART (art. 21-4) : un paragraphe du point 6, avec l'adresse où
l'exercer. Le site n'a pas de bouton pour cela, hors la mesure d'audience.

Une obligation légale (6-1-c) ne fonde aucune des trois : carnet d'entretien, liste des
copropriétaires et archives pèsent sur le syndic, pas sur qui édite ce site.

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

#: Le paragraphe posé à la fin du point 6, sous l'ancre `FIN_DES_DROITS`.
FIN_DES_DROITS = "<strong>CNIL</strong> — www.cnil.fr.</p>"
OPPOSITION = (
    "<p><strong>Droit d'opposition.</strong> Vous pouvez à tout moment, pour une raison tenant à "
    "votre situation particulière, vous opposer à un traitement fondé sur l'intérêt légitime "
    "(art.\xa021)\xa0: écrivez à l'adresse indiquée au point\xa01. Ce traitement cesse alors pour "
    "vos données, sauf si un motif légitime et impérieux l'emporte sur vos intérêts, vos droits "
    "et vos libertés, ou si elles servent à constater, exercer ou défendre un droit en justice. "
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
    "the address given in point\xa01. That processing of your data then stops, unless compelling "
    "legitimate grounds override your interests, rights and freedoms, or the data is used to "
    "establish, exercise or defend legal claims. Audience measurement can be refused from your "
    "profile, without giving a reason.</p>"
)

__all__ = ["BASES_LEGALES", "BASES_LEGALES_EN", "FIN_DES_DROITS", "OPPOSITION", "OPPOSITION_EN"]

"""Les bases légales du point 3 et les droits qui en découlent au point 6 (#3303).

« Communication résidents/CS » invoquait l'exécution du contrat (art. 6-1-b). Cette base
suppose un contrat avec la personne elle-même : un locataire n'est pas partie au règlement de
copropriété, et le responsable du traitement n'a de contrat avec aucun résident. L'intérêt
légitime (6-1-f) vaut pour tous ; il se nomme (art. 13-1-d). Le droit d'opposition qui
l'accompagne se présente À PART (art. 21-4) : un paragraphe du point 6, avec l'adresse où
l'exercer. Le site n'a pas de bouton pour cela, hors la mesure d'audience.

Une obligation légale (6-1-c) ne fonde aucune des trois : carnet d'entretien, liste des
copropriétaires et archives pèsent sur le syndic, pas sur qui édite ce site.

Les courriels ont un intérêt par nature d'envoi : le compte, et la vie de la résidence. La case
« Des autres bâtiments » n'est PAS un consentement (6-1-a) : `document_publie` part sans dire son
bâtiment, donc sans elle. La portabilité (art. 20) ne vaut
que pour un traitement fondé sur le consentement ou un contrat : le consentement seul, ici.

Les `*_ANCIEN` sont les lignes d'avant, FIGÉES : la migration 0432 les remplace exactement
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
    "<li><strong>Courriels envoyés par le site</strong> — ceux qui concernent votre compte "
    "(adresse à confirmer, mot de passe, sécurité, inscription, suppression) partent quels que "
    "soient vos réglages — base\xa0: intérêt légitime (art.\xa06-1-f) à vérifier qui accède au "
    "site et à prévenir chacun de ce qui touche son compte. La plupart de ceux qui portent sur "
    "la vie de la résidence, sur vos dossiers et sur vos demandes se coupent depuis votre "
    "profil. Partent quand même ceux dont l'expéditeur vous a choisi comme destinataire, et "
    "certains envois liés à une fonction\xa0: conseil syndical, syndic, gestionnaire du site — "
    "base\xa0: intérêt légitime (art.\xa06-1-f) à tenir chacun informé de ce qui le concerne dans "
    "la résidence.</li>"
)

#: 5hostachy.fr ne porte pas la ligne du gabarit (`TELEMETRIE_BASE_LEGALE`), mais celle-ci.
TELEMETRIE_USAGE_ANCIEN = (
    "<li><strong>Télémétrie d'usage</strong> — base\xa0: intérêt légitime (art.\xa06-1-f). "
    "Droit d'opposition exerçable via le profil utilisateur (opt-out).</li>"
)
TELEMETRIE_USAGE = (
    "<li><strong>Télémétrie d'usage</strong> — base\xa0: intérêt légitime (art.\xa06-1-f) à "
    "savoir quels écrans servent et qui utilise le site. "
    "Vous pouvez la refuser depuis votre profil, sans raison à donner.</li>"
)

#: Dans `TELEMETRIE_COLLECTE`. Seules les pages et les onglets vus portent le compte ; erreurs,
#: durées et formulaires n'en portent pas (`telemetry_collecte.TRAITEMENTS_A_PART`).
COLLECTE_ANCIEN = (
    "pages consultées et actions effectuées, rattachées à votre compte. Elle sert à savoir quels "
    "écrans servent, et à rien d'autre\xa0: elle n'alimente"
)
COLLECTE = (
    "pages et onglets consultés, rattachés à votre compte. Elle montre à l'administration du site "
    "quels écrans servent, qui utilise le site et quels comptes ne viennent plus. Elle n'alimente"
)

#: Dans `TELEMETRIE_BASE_LEGALE` : aucun écran ne croise une page et un nom.
INTERET_MESURE_ANCIEN = "à savoir quels écrans servent et à qui"
INTERET_MESURE = "à savoir quels écrans servent et qui utilise le site"

#: La ligne du gabarit jusqu'à l'accord (#4226), FIGÉE : la 0435 la remplace par
#: `contenus_legaux_accord.BASE_GABARIT`, et `TELEMETRIE_USAGE` par `USAGE`.
TELEMETRIE_BASE_LEGALE = (
    "<li><strong>Mesure d'audience interne</strong> — base : intérêt légitime "
    "(art. 6-1-f) à savoir quels écrans servent et qui utilise le site ; vous pouvez vous y "
    "opposer et effacer votre historique depuis votre profil (art. 17 et 21).</li>"
)

#: Dans la phrase qui énumère les droits, au point 6, après la limitation
#: (`contenus_legaux_vente.LIMITATION`, #4129).
LISTE_DES_DROITS_ANCIEN = "portabilité (art.\xa020), opposition (art.\xa021)"
LISTE_DES_DROITS = (
    "portabilité (art.\xa020) des données que vous avez fournies et dont le traitement repose sur votre "
    "consentement, opposition (art.\xa021)"
)

#: Le paragraphe posé à la fin du point 6, sous l'ancre `FIN_DES_DROITS`.
FIN_DES_DROITS = "<strong>CNIL</strong> — www.cnil.fr.</p>"
OPPOSITION = (
    "<p><strong>Droit d'opposition.</strong> Vous pouvez à tout moment, pour une raison tenant à "
    "votre situation particulière, vous opposer à un traitement fondé sur l'intérêt légitime "
    "(art.\xa021)\xa0: écrivez à l'adresse indiquée au point\xa01. Ce traitement cesse alors pour "
    "vous, sauf si le responsable vous démontre un motif légitime et impérieux qui l'emporte sur "
    "vos intérêts, vos droits et vos libertés, ou si vos données servent à constater, exercer ou défendre un droit en justice. "
    "Le rattachement à votre compte se refuse depuis votre profil, sans raison à donner.</p>"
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
    "the address given in point\xa01. That processing then stops for you, unless the "
    "controller demonstrates to you compelling legitimate grounds that override your interests, "
    "rights and freedoms, or your data is used to establish, exercise or defend legal claims. Linking to your account can be refused from your "
    "profile, without giving a reason.</p>"
)

COURRIELS_EN = (
    "<li><strong>E-mails sent by the site</strong> — those about your account (address to "
    "confirm, password, security, registration, deletion) are sent whatever your settings — "
    "basis: legitimate interest (Article\xa06(1)(f)) in verifying who accesses the site and in "
    "informing everyone of what affects their account. Most of those about life in the "
    "residence, your cases and your requests can be turned off from your profile. The following "
    "are still sent: those whose sender chose you as a recipient, and some of those linked to a "
    "role: co-owners' council, managing agent, website administrator — basis: legitimate "
    "interest (Article\xa06(1)(f)) in keeping everyone informed of what concerns them in the "
    "residence.</li>"
)

LISTE_DES_DROITS_EN = (
    "portability (Article\xa020) of the data you have provided and whose processing is based on your "
    "consent, objection (Article\xa021)"
)

#: Dans `ANONYMISATION_CONTENUS` : ce qu'une suppression de compte laisse dans un texte. Vrai
#: aussi des comptes supprimés avant #4137, dont l'en-tête des courriels n'est pas réécrit.
TEXTES_NON_REECRITS = "Les textes ne sont pas réécrits\xa0; pour faire retirer"
SON_NOM_PEUT_RESTER = (
    "Ce que chacun a écrit n'est pas modifié. Un nom ou une adresse électronique peut donc "
    "rester, par exemple dans une signature, un titre, un résumé, l'annonce d'une arrivée, la "
    "ligne «\xa0Mail reçu de …\xa0» de certains courriels, ou sur un dossier ouvert au "
    "nom de la personne. Pour faire retirer"
)

#: Dans `CONSERVATION_DONNEES` : la purge vide la fiche du transfert, pas le dossier.
AUTEUR_TRANSFERE_ANCIEN = (
    "le nom et l'adresse de leur premier auteur, gardés tant que le versement peut être défait, "
    "sont effacés dès qu'il est validé"
)
AUTEUR_TRANSFERE = (
    "le dossier peut garder le nom de leur premier auteur, et son adresse\xa0; ceux que note "
    "la fiche du transfert sont effacés dès que le versement est validé"
)

__all__ = [
    "AUTEUR_TRANSFERE",
    "AUTEUR_TRANSFERE_ANCIEN",
    "BASES_LEGALES",
    "BASES_LEGALES_EN",
    "COLLECTE",
    "COLLECTE_ANCIEN",
    "COURRIELS",
    "COURRIELS_EN",
    "FIN_DES_DROITS",
    "INTERET_MESURE",
    "INTERET_MESURE_ANCIEN",
    "LISTE_DES_DROITS",
    "LISTE_DES_DROITS_ANCIEN",
    "LISTE_DES_DROITS_EN",
    "OPPOSITION",
    "OPPOSITION_EN",
    "SON_NOM_PEUT_RESTER",
    "TELEMETRIE_BASE_LEGALE",
    "TELEMETRIE_USAGE",
    "TELEMETRIE_USAGE_ANCIEN",
    "TEXTES_NON_REECRITS",
]

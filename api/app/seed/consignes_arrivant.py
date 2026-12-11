"""Les consignes de la fiche arrivant — GABARIT DU PRODUIT (#1727).

Servies tant que rien n'a été saisi en base : `utils/consignes_arrivant` les lit
en repli. Elles restent **génériques**, sur le modèle de `contenus_legaux.py` :
le seed porte le produit, la base porte l'instance. Un nom de rue, un jour de
collecte ou le nom d'un syndic écrits ici seraient imprimés sur la fiche des
arrivants de toute autre copropriété (`specs/architecture/multi-coproprietes.md`).

Format : du TEXTE, jamais du HTML — `**gras**` pour l'emphase, une ligne par
consigne, et `{syndic}` pour le nom du syndic, lu au rendu dans le contrat
(`utils/syndic.nom_du_syndic`). Le pourquoi : `utils/consignes_arrivant`.
"""

#: La phrase d'accueil, sous « Bonjour et bienvenue ! » : même format de texte que les
#: consignes, et `{site}` pour l'adresse du site de la résidence (lue au rendu).
ACCUEIL_GABARIT = (
    "Vous venez d'emménager dans notre résidence. Ne restez pas sur le carreau\u202f! "
    "Consultez régulièrement les actualités sur le site {site} de la copropriété."
)

GABARIT: list[dict[str, str]] = [
    {
        "titre": "📦 1. Emménagement / déménagement",
        "contenu": (
            "Prévenez le conseil syndical du bâtiment concerné, **1 semaine à l'avance**, "
            "pour toute arrivée ou départ afin de permettre à ce dernier d'effectuer un état "
            "des lieux des parties communes avant et après.\n"
            "Pensez à demander l'autorisation à la mairie pour le stationnement des camions "
            "devant la copropriété.\n"
            "Protégez au mieux les parties communes lors des déménagements (ascenseur, "
            "escaliers, halls) et évacuez les cartons et encombrants rapidement, sans les "
            "laisser dans les couloirs ou les locaux à poubelles.\n"
            "Demander au syndic {syndic} de changer les noms sur la boîte aux lettres et "
            "l'interphone."
        ),
    },
    {
        "titre": "🗑 2. Sortie des poubelles et tri",
        "contenu": (
            "Déchets encombrants : **ne pas les laisser dans les parties communes**. "
            "Apportez-les à la déchèterie ou en collecte sur le trottoir, aux jours fixés "
            "par la commune pour votre rue."
        ),
    },
    {
        "titre": "🏢 3. Parties communes",
        "contenu": (
            "Gardez les couloirs, escaliers et halls propres. "
            "Ne laissez rien traîner : poubelles, poussettes, vélos, cartons, etc.\n"
            "Respectez la tranquillité des lieux : évitez de faire du bruit, surtout entre "
            "22h et 7h.\n"
            "Ne donnez pas de code ou de clé aux personnes non autorisées."
        ),
    },
]


# ── Le gabarit en anglais (#3338) ───────────────────────────────────────────
#
#  Un texte FOURNI PAR LE PRODUIT se traduit (#3291) : tant que la résidence garde le
#  gabarit, un lecteur anglais lit celui-ci, sans validation du conseil. Même forme que le
#  français — mêmes rubriques, mêmes pictogrammes et numéros, mêmes marqueurs — et les
#  termes du glossaire (`contrat/glossaire.json`) : 🔒 `test_consignes_anglais.py`.

ACCUEIL_GABARIT_EN = (
    "You have just moved into our residence. Don't miss out! "
    "Check the news regularly on the co-owned building's website, {site}."
)

GABARIT_EN: list[dict[str, str]] = [
    {
        "titre": "📦 1. Moving in / moving out",
        "contenu": (
            "Tell the co-owners' council of the block concerned **1 week in advance** of any "
            "move in or out, so that it can inspect the common parts before and after.\n"
            "Remember to ask the town hall for permission to park removal lorries in front of "
            "the co-owned building.\n"
            "Protect the common parts as well as you can during removals (lift, stairs, entrance "
            "halls) and clear away boxes and bulky items quickly, without leaving them in the "
            "corridors or the bin stores.\n"
            "Ask the managing agent {syndic} to change the names on the letterbox and the "
            "intercom."
        ),
    },
    {
        "titre": "🗑 2. Bins and recycling",
        "contenu": (
            "Bulky waste: **do not leave it in the common parts**. "
            "Take it to the recycling centre or put it out on the pavement for collection, on "
            "the days set by the local authority for your street."
        ),
    },
    {
        "titre": "🏢 3. Common parts",
        "contenu": (
            "Keep the corridors, stairs and entrance halls clean. "
            "Do not leave anything lying around: bins, pushchairs, bicycles, boxes, etc.\n"
            "Respect the peace and quiet of the building: avoid making noise, especially "
            "between 10 pm and 7 am.\n"
            "Do not give a code or a key to anyone who is not authorised."
        ),
    },
]

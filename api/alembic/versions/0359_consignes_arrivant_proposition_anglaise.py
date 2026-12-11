"""Les consignes de la résidence reçoivent leur traduction anglaise, PROPOSÉE au conseil (#3338).

Décision de Philippe du 10/12/2026 : les consignes de l'arrivant se traduisent,
« pré-traduites, le CS corrige ». La version anglaise n'est servie qu'une fois validée par
le conseil, dans l'écran où il édite les consignes (`utils/consignes_anglais`).

Cette migration enregistre, comme PROPOSITION et jamais comme version servie, la
traduction du texte qu'a posé la migration 0269 (#1727) — préparée au développement, sans
service de traduction : le texte ne sort pas du serveur. Le texte ne vit qu'ICI, pas dans
`api/app` : c'est une donnée de l'instance (`test_consignes_arrivant.py`).

Elle n'écrit que si le français en base est, mot pour mot, celui qu'elle traduit — les
rubriques de la 0269, et la phrase d'accueil du gabarit (jamais saisie) —, et qu'aucune
version anglaise n'existe. Toute autre base (saisie modifiée depuis, autre copropriété,
démo) n'est pas touchée : son conseil part de la pré-traduction du produit. Le retour
arrière ne retire la ligne que si elle est restée intacte.

Revision ID: 0359
Revises: 0358
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0359"
down_revision = "0358"
branch_labels = None
depends_on = None

CLE_FRANCAIS = "consignes_arrivant"
CLE_ACCUEIL = "accueil_arrivant"
CLE_ANGLAIS = "consignes_arrivant_anglais"

#: Le français traduit : les rubriques posées par la 0269, telles quelles.
CONSIGNES_FR = [
    {
        "titre": "📦 1. Emménagement / déménagement",
        "contenu": (
            "Prévenez le conseil syndical du bâtiment concerné, **1 semaine à l'avance**, "
            "pour toute arrivée ou départ afin de permettre à ce dernier d'effectuer un état des lieux "
            "des parties communes avant et après.\n"
            "Pensez à demander l'autorisation à la mairie pour le stationnement des camions devant la copropriété.\n"
            "Protégez au mieux les parties communes lors des déménagements (ascenseur, escaliers, halls) "
            "et évacuez les cartons et encombrants rapidement, sans les laisser dans les couloirs ou les locaux à poubelles.\n"
            "Demander au syndic {syndic} de changer les noms sur la boîte aux lettres et l'interphone."
        ),
    },
    {
        "titre": "🗑 2. Sortie des poubelles et tri",
        "contenu": (
            "Déchets encombrants : **ne pas les laisser dans les parties communes**. "
            "Apportez-les à la déchèterie ou en collecte sur le trottoir :\n"
            "**Boulevard Hostachy** : Collecte des encombrants à partir de 6h, "
            "le 3ème samedi de chaque mois. Sortir la veille après 19h.\n"
            "**Rue Maurice Berteaux** : Collecte des encombrants à partir de 6h, "
            "le 4ème samedi de chaque mois. Sortir la veille après 19h."
        ),
    },
    {
        "titre": "🏢 3. Parties communes",
        "contenu": (
            "Gardez les couloirs, escaliers et halls propres. "
            "Ne laissez rien traîner : poubelles, poussettes, vélos, cartons, etc.\n"
            "Respectez la tranquillité des lieux : évitez de faire du bruit, surtout entre 22h et 7h.\n"
            "Ne donnez pas de code ou de clé aux personnes non autorisées."
        ),
    },
]

#: La phrase d'accueil du gabarit, telle que la fiche la sert sans saisie.
ACCUEIL_FR = (
    "Vous venez d'emménager dans notre résidence. Ne restez pas sur le carreau ! "
    "Consultez régulièrement les actualités sur le site {site} de la copropriété."
)

#: La proposition — rubriques 1 et 3 et l'accueil : la traduction du gabarit ; rubrique 2 :
#: celle de la résidence. Termes du glossaire (`contrat/glossaire.json`).
CONSIGNES_EN = [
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
            "Take it to the recycling centre or put it out on the pavement for collection:\n"
            "**Boulevard Hostachy**: bulky waste is collected from 6 am on the 3rd Saturday "
            "of each month. Put it out the evening before, after 7 pm.\n"
            "**Rue Maurice Berteaux**: bulky waste is collected from 6 am on the 4th Saturday "
            "of each month. Put it out the evening before, after 7 pm."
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

ACCUEIL_EN = (
    "You have just moved into our residence. Don't miss out! "
    "Check the news regularly on the co-owned building's website, {site}."
)

#: La valeur écrite — la forme de `utils/consignes_anglais.VersionAnglaise`, la même
#: chaîne à l'aller et au retour.
VALEUR = json.dumps(
    {
        "consignes": CONSIGNES_EN,
        "accueil": ACCUEIL_EN,
        "etat": "proposee",
        "source": {"consignes": CONSIGNES_FR, "accueil": ACCUEIL_FR},
    },
    ensure_ascii=False,
)


def _valeur(conn, cle: str) -> str | None:
    return conn.execute(
        sa.text("SELECT valeur FROM config_site WHERE cle = :cle").bindparams(cle=cle)
    ).scalar()


def _francais_traduit(conn) -> bool:
    """Le français en base est-il celui que la proposition traduit ? Lu, jamais supposé."""
    consignes = _valeur(conn, CLE_FRANCAIS)
    try:
        if not consignes or json.loads(consignes) != CONSIGNES_FR:
            return False
    except ValueError:
        return False
    accueil = (_valeur(conn, CLE_ACCUEIL) or "").strip()
    return accueil in ("", ACCUEIL_FR)


def upgrade():
    conn = op.get_bind()
    if _valeur(conn, CLE_ANGLAIS) is not None or not _francais_traduit(conn):
        return
    conn.execute(
        sa.text("INSERT INTO config_site (cle, valeur) VALUES (:cle, :valeur)").bindparams(
            cle=CLE_ANGLAIS, valeur=VALEUR
        )
    )


def downgrade():
    op.get_bind().execute(
        sa.text("DELETE FROM config_site WHERE cle = :cle AND valeur = :valeur").bindparams(
            cle=CLE_ANGLAIS, valeur=VALEUR
        )
    )

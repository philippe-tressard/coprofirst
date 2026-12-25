"""Les mentions légales disent que le relais déchiffre les connexions (#3870).

Celles de l'instance de référence disaient de Cloudflare qu'il « voit passer le trafic
chiffré ». C'est faux : il termine le chiffrement à sa bordure (le `Caddyfile` sert en HTTP
derrière le tunnel), et la politique de confidentialité le dit depuis la 0389 (#3806). La
phrase neuve a été acceptée mot pour mot par Philippe le 25/12/2026.

Phrase écrite à la main dans Admin › Pages légales : elle n'a pas de gabarit
(`seed/contenus_legaux_identite` demande à chaque installation de nommer son relais).
Remplacement exact, sur le modèle de la 0301 : une installation qui ne l'a jamais eue, ou
qui l'a retouchée, ne change pas. Le texte modifié redevient « à relire ». Donnée seule :
l'image précédente lit la même clé (#1757).

Revision ID: 0413
Revises: 0412
"""

from alembic import op

from app.utils.textes_livres import remplacer_passage

revision = "0413"
down_revision = "0412"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "mentions_legales"}

#: Tels qu'en base, caractère pour caractère (relevé du 25/12/2026).
ANCIENNE = (
    "À ce titre, il voit passer le trafic chiffré mais n'héberge ni la base de données ni "
    "les documents."
)
NOUVELLE = (
    "À ce titre, il déchiffre les connexions avant de les relayer et voit donc passer le "
    "contenu des échanges, mais n'héberge ni la base de données ni les documents."
)


def upgrade() -> None:
    remplacer_passage(op.get_bind(), TABLE, CLE, COLONNE, ANCIENNE, NOUVELLE)


def downgrade() -> None:
    remplacer_passage(op.get_bind(), TABLE, CLE, COLONNE, NOUVELLE, ANCIENNE)

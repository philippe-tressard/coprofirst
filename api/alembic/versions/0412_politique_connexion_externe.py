"""La politique dit ce qu'apprennent Google et Apple, et ce que le site en garde (#3775).

La puce rejoint la liste des services tiers, à sa fin ; l'intitulé passe de « Six » à « Sept
fonctions » (`FONCTIONS_TIERS`), l'ancien mot écrit ici. L'intitulé ne change que si la puce
est servie : un texte que l'administration a réécrit autrement reste tel quel. Données
seules : l'image précédente lit la même clé (#1757).

Revision ID: 0412
Revises: 0411
"""

from alembic import op

from app.seed.contenus_legaux import FONCTIONS_TIERS
from app.seed.contenus_legaux_connexion_externe import CONNEXION_EXTERNE, FIN_DES_TIERS
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0412"
down_revision = "0411"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}
FONCTIONS_TIERS_SIX = (
    "Six fonctions font passer des informations par un service tiers lorsqu'elles sont activées"
)


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    puce = selon_forme_servie(texte, CONNEXION_EXTERNE)
    if puce not in texte:
        if not remplacer_passage(conn, TABLE, CLE, COLONNE, FIN_DES_TIERS, puce + FIN_DES_TIERS):
            return
    remplacer_passage(conn, TABLE, CLE, COLONNE, FONCTIONS_TIERS_SIX, FONCTIONS_TIERS)


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    puce = selon_forme_servie(texte, CONNEXION_EXTERNE)
    if remplacer_passage(conn, TABLE, CLE, COLONNE, puce + FIN_DES_TIERS, FIN_DES_TIERS):
        remplacer_passage(conn, TABLE, CLE, COLONNE, FONCTIONS_TIERS, FONCTIONS_TIERS_SIX)

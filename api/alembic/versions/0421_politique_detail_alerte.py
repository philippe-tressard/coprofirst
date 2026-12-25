"""La politique dit tout ce que le téléphone lit d'une alerte, et ce qu'une montre en reprend (#4072).

Le texte ne nommait pas les étiquettes que rend `GET /appareils/avertissement`, et disait qu'une
montre ne reçoit rien de plus que l'avis : faux dès qu'une app affiche le détail. Sous l'ancre
exacte — un texte que l'administrateur a réécrit ne change pas. Données seules : l'image
précédente lit la même clé (#1757).

Revision ID: 0421
Revises: 0419
"""

from alembic import op

from app.seed.contenus_legaux_notifications import DETAIL_ALERTE
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0421"
down_revision = "0419"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _passer(passages) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for avant, servi in passages:
        avant, servi = selon_forme_servie(texte, avant), selon_forme_servie(texte, servi)
        remplacer_passage(conn, TABLE, CLE, COLONNE, avant, servi)


def upgrade() -> None:
    _passer(DETAIL_ALERTE)


def downgrade() -> None:
    _passer((servi, avant) for avant, servi in DETAIL_ALERTE)

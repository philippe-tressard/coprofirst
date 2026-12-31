"""Le périmètre où se range une clé, un matériel ou un consommable, à côté du lieu exact

« Local EAU » ne dit pas dans quel bâtiment. Facultatif : les fiches existantes n'en ont pas, et
un nom et un lieu exact suffisent toujours. À ne pas confondre avec « perimetre_cible », ce que
la clé ouvre.

Revision ID: 0460
Revises: 0459
"""

import sqlalchemy as sa

from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0460"
down_revision = "0459"
branch_labels = None
depends_on = None

TABLE = "objet_commun"  # constante du fichier
COLONNE = "rangement_perimetre"


def upgrade() -> None:
    if COLONNE not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column(COLONNE, sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column(TABLE, COLONNE)

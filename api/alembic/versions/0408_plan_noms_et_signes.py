"""Le plan des lots : le nom d'un local technique, et les signes d'un niveau (#3999)

`plan_zone.nom` dit lequel est ce local ; `plan_niveau.signes` porte les points posés sur le
dessin (extincteur, bacs de tri, sortie du parking…), en JSON comme ses contours. Deux colonnes
neuves avec leur défaut : l'image précédente les ignore (#1757).

Revision ID: 0408
Revises: 0407
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0408"
down_revision = "0407"
branch_labels = None
depends_on = None

AJOUTS = (("plan_zone", "nom", ""), ("plan_niveau", "signes", "[]"))  # constantes du fichier


def upgrade() -> None:
    for table, colonne, defaut in AJOUTS:
        if colonne not in colonnes_presentes(op.get_bind(), table):
            op.add_column(
                table, sa.Column(colonne, sa.String(), nullable=False, server_default=defaut)
            )


def downgrade() -> None:
    for table, colonne, _ in AJOUTS:
        op.drop_column(table, colonne)

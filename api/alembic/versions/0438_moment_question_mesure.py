"""Quand poser la question de la mesure d'audience : `telemetrie_question` (#4255)

Colonne neuve et nullable, sans reprise : `NULL` dit « pas encore venue » pour tous les
comptes, et l'image précédente l'ignore (#1757). Un compte qui avait fermé la fenêtre avant
elle n'en a laissé aucune trace : elle lui revient une fois, à une visite d'un autre jour.

Revision ID: 0438
Revises: 0437
"""

import sqlalchemy as sa

from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0438"
down_revision = "0437"
branch_labels = None
depends_on = None

TABLE, COLONNE = "utilisateur", "telemetrie_question"


def upgrade() -> None:
    if COLONNE not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column(COLONNE, sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column(TABLE, COLONNE)

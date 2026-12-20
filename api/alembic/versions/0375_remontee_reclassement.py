"""La catégorie que l'éditeur propose à l'auteur d'un bug remonté (#3733, lot 2c).

Un AJOUT seul (#1757) : une colonne nullable sur `remontee_bug`, que la version précédente
du code ne lit pas — revenir à son image ne demande aucune restauration. Elle ne garde
qu'un code de catégorie, jamais un texte.

Revision ID: 0375
Revises: 0374
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0375"
down_revision = "0374"
branch_labels = None
depends_on = None


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if "reclassement_propose" not in colonnes_presentes(op.get_bind(), "remontee_bug"):
        op.add_column("remontee_bug", sa.Column("reclassement_propose", sa.String(), nullable=True))


def downgrade() -> None:
    if "reclassement_propose" in colonnes_presentes(op.get_bind(), "remontee_bug"):
        op.drop_column("remontee_bug", "reclassement_propose")

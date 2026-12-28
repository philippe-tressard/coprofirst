"""Le stand-by d'une affaire, et l'état « à confirmer » ajouté au type (#4298)

`ticket.stand_by_reprise` est neuve et nullable. La valeur `a_confirmer` entre au type
énuméré sans qu'aucune ligne la porte : la version qui l'écrira viendra après celle qui
sait la lire (#1757).

Revision ID: 0442
Revises: 0441
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0442"
down_revision = "0441"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "stand_by_reprise" not in colonnes_presentes(bind, "ticket"):
        op.add_column("ticket", sa.Column("stand_by_reprise", sa.Date(), nullable=True))
    #  `ALTER TYPE … ADD VALUE` se valide hors de la transaction de la migration.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE statutticket ADD VALUE IF NOT EXISTS 'a_confirmer'")


def downgrade() -> None:
    op.drop_column("ticket", "stand_by_reprise")

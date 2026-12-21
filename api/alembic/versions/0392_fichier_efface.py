"""Les fichiers effacés, par l'empreinte de leur clé : la table `fichier_efface` (#3878)

La bascule copie le volume `uploads` vers le pair par un ajout sans retrait, et le
failover ne copie rien : un fichier effacé sur l'actif revenait avec le pair. La base,
elle, est répliquée — le pair y lit ce qui a été effacé, et le rejoue sur son volume
quand il prend la main (`utils/effacements`). Table neuve : l'image précédente l'ignore,
revenir en arrière reste un changement d'image (#1757).

Revision ID: 0392
Revises: 0391
"""

import sqlalchemy as sa

from alembic import op

revision = "0392"
down_revision = "0391"
branch_labels = None
depends_on = None

TABLE = "fichier_efface"


def upgrade() -> None:
    if TABLE in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("empreinte", sa.String(), nullable=False),
        sa.Column("efface_le", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_fichier_efface_empreinte", TABLE, ["empreinte"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_fichier_efface_empreinte", table_name=TABLE)
    op.drop_table(TABLE)

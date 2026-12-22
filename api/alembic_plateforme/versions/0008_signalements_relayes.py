"""La table des tickets de signalement ouverts pour une réplique (#3734).

Le relais des signalements (`registre/relais_signalements.py`, `remontee-bugs.md` §7)
y range, à chaque ouverture, le numéro du ticket, l'installation qui l'a demandé et la
clé de son dossier : elle cloisonne les répliques entre elles, et rend l'ouverture
idempotente pour chacune (unique par installation et clé). Aucune donnée de résident.

Une table neuve : compatible avec l'image précédente, qui ne la lit pas. Le retour
arrière la retire, et les tickets déjà ouverts restent au dépôt, sans relais.
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

TABLE = "signalement_relaye"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("numero", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("identifiant", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(200), nullable=False),
        sa.Column("cree_le", sa.DateTime, nullable=False),
        sa.UniqueConstraint("identifiant", "reference"),
    )
    op.create_index("ix_signalement_relaye_identifiant", TABLE, ["identifiant"])
    op.create_index("ix_signalement_relaye_cree_le", TABLE, ["cree_le"])


def downgrade():
    op.drop_table(TABLE)

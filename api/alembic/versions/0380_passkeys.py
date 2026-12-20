"""Les passkeys d'un compte et leurs défis (#3775).

Un AJOUT seul (#1757) : deux tables neuves, que la version précédente du code ne lit
pas — revenir à son image ne demande aucune restauration, et aucun compte existant
n'est touché : une passkey ne naît que d'un geste de la personne, depuis son Profil.

Revision ID: 0380
Revises: 0379
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import tables_presentes

revision = "0380"
down_revision = "0379"
branch_labels = None
depends_on = None

PASSKEY = "passkey"
DEFI = "defi_passkey"


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    tables = tables_presentes(op.get_bind())
    if PASSKEY not in tables:
        op.create_table(
            PASSKEY,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column(
                "utilisateur_id", sa.Integer, sa.ForeignKey("utilisateur.id"), nullable=False
            ),
            sa.Column("identifiant", sa.String, nullable=False),
            sa.Column("cle_publique", sa.String, nullable=False),
            sa.Column("compteur", sa.Integer, nullable=False, server_default="0"),
            sa.Column("nom", sa.String, nullable=False),
            sa.Column("cree_le", sa.DateTime, nullable=False),
            sa.Column("utilisee_le", sa.DateTime, nullable=True),
        )
        op.create_index("ix_passkey_utilisateur_id", PASSKEY, ["utilisateur_id"])
        op.create_index("ix_passkey_identifiant", PASSKEY, ["identifiant"], unique=True)
    if DEFI not in tables:
        op.create_table(
            DEFI,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("defi", sa.String, nullable=False),
            sa.Column("usage", sa.String, nullable=False),
            #  Sans clé étrangère : un défi vit cinq minutes (`models/passkeys.DefiPasskey`).
            sa.Column("utilisateur_id", sa.Integer, nullable=True),
            sa.Column("expire_le", sa.DateTime, nullable=False),
        )
        op.create_index("ix_defi_passkey_defi", DEFI, ["defi"], unique=True)


def downgrade() -> None:
    op.drop_table(DEFI)
    op.drop_table(PASSKEY)

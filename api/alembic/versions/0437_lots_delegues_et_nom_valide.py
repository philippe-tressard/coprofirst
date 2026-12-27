"""Un lot tenu d'une délégation s'éteint avec elle, un nom changé garde celui que le conseil a
validé (#4231, #4232).

Trois colonnes facultatives et vides : l'image précédente les ignore (#1757). Les liens d'avant ne
portent aucune délégation, et tout nom d'avant est réputé validé.

Revision ID: 0437
Revises: 0436
"""

import sqlalchemy as sa

from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0437"
down_revision = "0436"
branch_labels = None
depends_on = None

INDEX = "ix_user_lot_delegation_id"
CLE = "fk_user_lot_delegation_id"
NOMS = ("nom_valide", "prenom_valide")


def upgrade() -> None:
    if "delegation_id" not in colonnes_presentes(op.get_bind(), "user_lot"):
        op.add_column("user_lot", sa.Column("delegation_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            CLE, "user_lot", "delegation", ["delegation_id"], ["id"], ondelete="SET NULL"
        )
        op.create_index(INDEX, "user_lot", ["delegation_id"])
    deja = colonnes_presentes(op.get_bind(), "utilisateur")
    for nom in NOMS:
        if nom not in deja:
            op.add_column("utilisateur", sa.Column(nom, sa.String(), nullable=True))


def downgrade() -> None:
    for nom in NOMS:
        op.drop_column("utilisateur", nom)
    op.drop_index(INDEX, table_name="user_lot")
    op.drop_constraint(CLE, "user_lot", type_="foreignkey")
    op.drop_column("user_lot", "delegation_id")

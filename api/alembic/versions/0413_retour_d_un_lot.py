"""Un lot rendu par son locataire se trace, avec ou sans bail (#4055).

`geste_bail` reçoit le motif et le commentaire, et accepte un geste sans bail : un locataire
rattaché à un lot par le fichier du syndic n'a pas de bail. Colonnes nullables, contrainte
levée : l'image précédente lit et écrit la table comme avant (#1757).

Revision ID: 0413
Revises: 0412
"""

import sqlalchemy as sa

from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0413"
down_revision = "0412"
branch_labels = None
depends_on = None

TABLE = "geste_bail"  # identifiant : constante du fichier
AJOUTS = {"motif": 20, "commentaire": 500}


def upgrade() -> None:
    presentes = colonnes_presentes(op.get_bind(), TABLE)
    for nom, longueur in AJOUTS.items():
        if nom not in presentes:
            op.add_column(TABLE, sa.Column(nom, sa.String(length=longueur), nullable=True))
    op.alter_column(TABLE, "bail_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    #  Les gestes sans bail n'ont pas de place dans l'ancienne table.
    op.execute(sa.text("DELETE FROM geste_bail WHERE bail_id IS NULL"))
    op.alter_column(TABLE, "bail_id", existing_type=sa.Integer(), nullable=False)
    for nom in AJOUTS:
        op.drop_column(TABLE, nom)

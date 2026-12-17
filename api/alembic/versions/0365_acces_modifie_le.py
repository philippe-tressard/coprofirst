"""La date de dernière modification d'un badge ou d'une télécommande (demande du 17/12/2026).

La vue « Badges & TC » du conseil montre, après le statut, quand l'objet a été modifié en
dernier — par le conseil depuis cet écran, ou par son porteur depuis « Mes lots & accès ».
`NULL` = jamais modifié depuis sa création : les objets existants partent sans date, rien
ne se reconstitue (on ne sait pas ce qui les a changés avant).

Un AJOUT seul (#1757) : une colonne nullable, que l'image précédente ignore.

Revision ID: 0364
Revises: 0363
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0364"
down_revision = "0363"
branch_labels = None
depends_on = None

TABLES = ("vigik", "telecommande")  # identifiants : constantes du fichier
COLONNE = "modifie_le"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    for table in TABLES:
        if COLONNE not in colonnes_presentes(op.get_bind(), table):
            op.add_column(table, sa.Column(COLONNE, sa.DateTime(), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        if COLONNE in colonnes_presentes(op.get_bind(), table):
            op.drop_column(table, COLONNE)

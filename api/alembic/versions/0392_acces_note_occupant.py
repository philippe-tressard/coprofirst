"""La note du conseil POUR L'OCCUPANT d'un badge ou d'une TC (21/12/2026).

Le commentaire de l'objet (0366) est lu par le conseil seul : un texte libre y parle de
personnes, et ce qui y est déjà écrit l'a été pour le conseil. La note est un second
texte, écrit pour être lu par ceux qui voient l'objet dans « Mes lots & accès ». Les
objets existants partent sans note : aucun commentaire déjà saisi ne devient lisible.

Un AJOUT seul (#1757) : une colonne texte nullable — l'image précédente l'ignore.

Revision ID: 0392
Revises: 0391
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0392"
down_revision = "0391"
branch_labels = None
depends_on = None

TABLES = ("vigik", "telecommande")  # identifiants : constantes du fichier
NOTE = "note_occupant"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    for table in TABLES:
        if NOTE not in colonnes_presentes(op.get_bind(), table):
            op.add_column(table, sa.Column(NOTE, sa.String(), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        if NOTE in colonnes_presentes(op.get_bind(), table):
            op.drop_column(table, NOTE)

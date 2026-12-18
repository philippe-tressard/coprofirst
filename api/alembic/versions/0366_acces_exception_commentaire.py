"""L'exception décidée par le conseil et le commentaire d'un badge ou d'une TC (18/12/2026).

Le conseil peut écarter un badge ou une télécommande de la règle de la copropriété
(`exception_cs`), et noter sur l'objet un motif ou une difficulté (`commentaire`). Les
objets existants partent sans exception ni commentaire.

Un AJOUT seul (#1757) : une colonne booléenne avec `server_default`, une colonne texte
nullable — l'image précédente les ignore.

Revision ID: 0366
Revises: 0365
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0366"
down_revision = "0365"
branch_labels = None
depends_on = None

TABLES = ("vigik", "telecommande")  # identifiants : constantes du fichier
EXCEPTION = "exception_cs"  # identifiant : constante du fichier
COMMENTAIRE = "commentaire"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    for table in TABLES:
        presentes = colonnes_presentes(op.get_bind(), table)
        if EXCEPTION not in presentes:
            op.add_column(
                table,
                sa.Column(EXCEPTION, sa.Boolean(), nullable=False, server_default=sa.false()),
            )
        if COMMENTAIRE not in presentes:
            op.add_column(table, sa.Column(COMMENTAIRE, sa.String(), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        presentes = colonnes_presentes(op.get_bind(), table)
        for colonne in (COMMENTAIRE, EXCEPTION):
            if colonne in presentes:
                op.drop_column(table, colonne)

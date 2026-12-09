"""Chacun choisit la langue de son interface : français, anglais, ou celle de son appareil (#3296).

Décision de Philippe du 09/12/2026 (#3291) : la langue suit chaque utilisateur, par
défaut celle de son navigateur ou de son appareil, modifiable dans son profil.
`NULL` = « suivre l'appareil » : la langue qui s'applique se calcule à la requête
(`utils/langue`), elle ne s'écrit pas — personne n'a rien à migrer.

Colonne additive et nullable : rien ne change pour personne tant qu'il n'y touche
pas, et l'image précédente l'ignore (#1757).

Revision ID: 0358
Revises: 0357
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0358"
down_revision = "0357"
branch_labels = None
depends_on = None

TABLE = "utilisateur"  # identifiant : constante du fichier
COLONNE = "langue"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if COLONNE not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column(COLONNE, sa.String(), nullable=True))


def downgrade() -> None:
    if COLONNE in colonnes_presentes(op.get_bind(), TABLE):
        op.drop_column(TABLE, COLONNE)

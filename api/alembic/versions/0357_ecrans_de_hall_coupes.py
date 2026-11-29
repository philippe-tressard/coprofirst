"""Les écrans de hall coupés (#3183, décision du 29/11/2026) : leurs lignes sont ARCHIVÉES.

Un écran de hall allumé lit sans cesse et n'aurait jamais expiré : il se coupe. Le code de
cette version ne lui ouvre plus aucune route (la portée « écran » a quitté la table) ; la
migration le dit en base — chaque ligne d'`ecran` reçoit `coupe_le`, rien n'est supprimé.

Un AJOUT seul (#1757) : une colonne nullable. Retour : `coupe_le` est vidé, et la version
précédente du code — qui ne lit pas la colonne — sert de nouveau les écrans. La colonne
reste ; elle partira avec la table, au second temps de la contraction.

Revision ID: 0357
Revises: 0356
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import text

from app.utils import horloge
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0357"
down_revision = "0356"
branch_labels = None
depends_on = None

TABLE = "ecran"  # identifiant : constante du fichier
COLONNE = "coupe_le"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if COLONNE not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column(COLONNE, sa.DateTime(), nullable=True))
    #  Les identifiants sont ceux des constantes TABLE et COLONNE, écrits en clair.
    op.execute(
        text("UPDATE ecran SET coupe_le = :maintenant WHERE coupe_le IS NULL").bindparams(
            maintenant=horloge.maintenant()
        )
    )


def downgrade() -> None:
    if COLONNE in colonnes_presentes(op.get_bind(), TABLE):
        op.execute(text("UPDATE ecran SET coupe_le = NULL"))

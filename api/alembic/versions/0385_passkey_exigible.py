"""Un compte créé après le lot 1b porte `passkey_exigible` : administrateur, sa passkey est exigée (#3775).

Arbitré le 20/12/2026 : seule exception à « rien n'est obligatoire », la passkey d'un
administrateur dont le compte est créé APRÈS la livraison, présentée à chaque connexion
(`app/auth/passkey_admin`). Les comptes déjà inscrits ne reçoivent aucune contrainte
nouvelle : la colonne naît FAUSSE pour eux (`server_default`), et l'inscription comme le
seed la posent vraie sur les comptes à venir. La borne est donc celle de chaque
installation — le jour où elle reçoit cette migration —, jamais une date écrite dans le code.

Colonne additive : l'image précédente l'ignore (#1757).

Revision ID: 0385
Revises: 0384
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0385"
down_revision = "0384"
branch_labels = None
depends_on = None


TABLE = "utilisateur"  # identifiant : constante du fichier
COLONNE = "passkey_exigible"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if COLONNE not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(
            TABLE, sa.Column(COLONNE, sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    if COLONNE in colonnes_presentes(op.get_bind(), TABLE):
        op.drop_column(TABLE, COLONNE)

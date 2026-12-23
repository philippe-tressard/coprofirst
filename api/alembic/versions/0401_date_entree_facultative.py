"""La date d'entrée d'un bail devient facultative (#3956)

Le conseil enregistre aussi des locataires en place depuis longtemps, dont personne ne
connaît la date d'arrivée : en inventer une la ferait passer pour vraie. Une colonne qui
ACCEPTE le vide reste lisible par l'image précédente tant qu'aucun vide n'est saisi.

Revision ID: 0401
Revises: 0400
"""

import sqlalchemy as sa

from alembic import op

revision = "0401"
down_revision = "0400"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("location_bail", "date_entree", existing_type=sa.Date(), nullable=True)


def downgrade() -> None:
    #  Le jour de la saisie : la valeur que l'API sert déjà aux apps (`utils/entree_bail`).
    op.execute("UPDATE location_bail SET date_entree = cree_le::date WHERE date_entree IS NULL")
    op.alter_column("location_bail", "date_entree", existing_type=sa.Date(), nullable=False)

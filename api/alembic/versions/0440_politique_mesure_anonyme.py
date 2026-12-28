"""La politique dit la mesure comptée sans le nom (#4287)

À part de la 0439 : le pré-check rejoue toute migration qui nomme un texte légal en mémoire,
sans base — elle ne fait donc que du texte. Chaque passage se remplace là où il est resté
identique.

Revision ID: 0440
Revises: 0439
"""

from alembic import op

from app.seed.contenus_legaux_anonyme import PASSAGES
from app.utils.textes_livres import remplacer_passages

revision = "0440"
down_revision = "0439"
branch_labels = None
depends_on = None

POLITIQUE = ("config_site", {"cle": "politique_confidentialite"}, "valeur")


def upgrade() -> None:
    remplacer_passages(op.get_bind(), *POLITIQUE, PASSAGES)


def downgrade() -> None:
    inverse = [(apres, avant) for avant, apres in PASSAGES]
    remplacer_passages(op.get_bind(), *POLITIQUE, inverse)

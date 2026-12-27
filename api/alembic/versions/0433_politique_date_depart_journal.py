"""La politique dit que le journal de sécurité garde la date d'un départ (#4132).

Une phrase insérée après son ancre exacte, dans « Journal de sécurité » — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0433
Revises: 0432
"""

from alembic import op

from app.seed.contenus_legaux_depart import DATE_AU_JOURNAL, JAMAIS_SON_ADRESSE
from app.utils.textes_livres import inserer_apres, remplacer_passage

revision = "0433"
down_revision = "0432"
branch_labels = None
depends_on = None

#: Table, ligne et colonne. Ni insécable ni puce dans ces phrases : la forme de l'éditeur est
#: celle du gabarit.
POLITIQUE = ("config_site", {"cle": "politique_confidentialite"}, "valeur")


def upgrade() -> None:
    inserer_apres(op.get_bind(), *POLITIQUE, JAMAIS_SON_ADRESSE, DATE_AU_JOURNAL)


def downgrade() -> None:
    remplacer_passage(
        op.get_bind(), *POLITIQUE, JAMAIS_SON_ADRESSE + DATE_AU_JOURNAL, JAMAIS_SON_ADRESSE
    )

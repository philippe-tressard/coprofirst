"""Les sondages déjà arrêtés à la main reçoivent une échéance, pour rejoindre les Archives.

#3795 : arrêter un sondage ne posait que `cloture_forcee`, alors que les Archives ne lisent
que `cloture_le` (`utils/archivage.REGLES["sondage"]`). Un sondage arrêté sans échéance n'y
arrivait jamais ; arrêté avant la sienne, il attendait 30 jours après une date future. Le
code avance désormais l'échéance à l'instant de l'arrêt (`cloturer_sondage`) ; cette
migration rattrape ceux qui sont déjà arrêtés.

L'instant réel de l'arrêt n'a été écrit nulle part : l'échéance posée est celle de la
migration, en UTC naïf comme toutes les dates de la base. Ces sondages rejoignent donc les
Archives 30 jours après la mise en production — rien ne disparaît d'un coup de la liste.

Données seules : l'image précédente lit les mêmes colonnes (#1757). Le retour arrière ne
retire rien : on ne saurait plus quelles échéances ont été posées ici.

Revision ID: 0380
Revises: 0379
"""

import sqlalchemy as sa
from alembic import op

revision = "0380"
down_revision = "0379"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(
            "UPDATE sondage SET cloture_le = (now() AT TIME ZONE 'utc') "
            "WHERE cloture_forcee "
            "AND (cloture_le IS NULL OR cloture_le > (now() AT TIME ZONE 'utc'))"
        )
    )


def downgrade() -> None:
    pass

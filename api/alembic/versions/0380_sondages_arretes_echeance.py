"""Les sondages déjà arrêtés à la main reçoivent une échéance, pour rejoindre les Archives.

#3795 : arrêter un sondage ne posait que `cloture_forcee`, alors que les Archives ne lisent
que `cloture_le` (`utils/archivage.REGLES["sondage"]`). Un sondage arrêté sans échéance n'y
arrivait jamais ; arrêté avant la sienne, il attendait 30 jours après une date future. Le
code avance désormais l'échéance à l'instant de l'arrêt (`sondages/commun.arreter`) ; cette
migration rattrape ceux qui sont déjà arrêtés.

L'instant réel de l'arrêt n'a été écrit nulle part. La date posée est son meilleur témoin
dans la base : le DERNIER VOTE — un sondage arrêté refuse tout vote, l'arrêt est donc venu
après —, ou sa création s'il n'en a reçu aucun. Pas l'instant de la migration : le fil date
la carte d'un sondage clos par `cloture_le`, et des sondages arrêtés depuis des semaines y
seraient remontés en tête, la fiche les disant « Clôturé le » jour de la mise en production.
Un sondage arrêté il y a plus de 30 jours rejoint donc les Archives dès la migration.

Une échéance FUTURE est remplacée (`standards/06` §5) : plus rien ne la lit une fois le
sondage arrêté — `sondage_clos` passe par `cloture_forcee` —, et la fiche l'affichait comme
une clôture passée. Une échéance passée est gardée.

Données seules : l'image précédente lit les mêmes colonnes (#1757). Le retour arrière ne
remet rien : on ne saurait plus quelles échéances ont été posées ici.

Revision ID: 0380
Revises: 0379
"""

import sqlalchemy as sa
from alembic import op

from app.utils import horloge

revision = "0380"
down_revision = "0379"
branch_labels = None
depends_on = None


def upgrade() -> None:
    #  Même règle que `arreter` : seule une échéance absente ou encore future est remplacée,
    #  jugée à l'horloge du code (UTC naïf), pas à celle de PostgreSQL.
    op.get_bind().execute(
        sa.text(
            "UPDATE sondage AS s SET cloture_le = t.temoin "
            "FROM ("
            "  SELECT s2.id, GREATEST(s2.cree_le, MAX(v.cree_le)) AS temoin "
            "  FROM sondage s2 LEFT JOIN vote_sondage v ON v.sondage_id = s2.id "
            "  WHERE s2.cloture_forcee GROUP BY s2.id, s2.cree_le"
            ") AS t "
            "WHERE s.id = t.id "
            "AND (s.cloture_le IS NULL OR s.cloture_le > :maintenant)"
        ).bindparams(maintenant=horloge.maintenant())
    )


def downgrade() -> None:
    pass

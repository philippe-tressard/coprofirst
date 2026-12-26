"""Second temps : `jeton_montre.vu_le` et `jeton_avertissement.vu_le` quittent la base (#4105).

La dernière lecture d'une montre (#4073) et celle d'une alerte par un téléphone (#4072)
n'étaient montrées ni lues nulle part. Le premier temps les a vidées (0418) et sorties des
modèles en v4.45.0, annoncées dans `CONTRACTIONS` (`tests/aides_contractions.py`) ; cette
migration, d'une version ultérieure, retire les colonnes. La preuve qu'elles sont vides est
lue sur la production, dans `PREUVES_SANS_PERTE`.

Aucune image depuis la v4.45.0 ne nomme ces colonnes : revenir en arrière reste un
changement d'image (#1757). `television.vu_le` et `appareil.vu_le` restent : la première se
lit au profil, la seconde sert à la purge.

Une base posée après le premier temps (`create_all`) n'a pas ces colonnes : la migration ne
retire que ce qui existe. Les appels sont écrits en littéral : c'est ce que
`test_migrations_compatibles.py` sait lire.

Revision ID: 0423
Revises: 0422
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0423"
down_revision = "0422"
branch_labels = None
depends_on = None


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if "vu_le" in colonnes_presentes(op.get_bind(), "jeton_montre"):
        op.drop_column("jeton_montre", "vu_le")
    if "vu_le" in colonnes_presentes(op.get_bind(), "jeton_avertissement"):
        op.drop_column("jeton_avertissement", "vu_le")


def downgrade() -> None:
    #  Les colonnes reviennent vides, comme la 0418 les avait laissées.
    if "vu_le" not in colonnes_presentes(op.get_bind(), "jeton_montre"):
        op.add_column("jeton_montre", sa.Column("vu_le", sa.DateTime(), nullable=True))
    if "vu_le" not in colonnes_presentes(op.get_bind(), "jeton_avertissement"):
        op.add_column("jeton_avertissement", sa.Column("vu_le", sa.DateTime(), nullable=True))

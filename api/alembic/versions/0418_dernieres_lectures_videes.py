"""La dernière lecture d'une montre et d'un téléphone ne se garde plus (#4072, #4073).

`jeton_montre.vu_le` et `jeton_avertissement.vu_le` étaient écrites à chaque lecture, sans
qu'aucun écran ni aucune purge ne s'en serve. Le code cesse de les écrire, et ce qui l'a été
s'efface. Celle d'une télévision reste : la personne la voit dans son profil.

Les colonnes restent, nullables : l'image précédente les lit (#1757). Leur retrait est
annoncé dans `CONTRACTIONS`. Le retour arrière ne rend pas les dates : elles sont effacées.
Une base neuve, créée des modèles, n'a jamais eu ces colonnes : rien à y effacer.

Revision ID: 0418
Revises: 0417
"""

import sqlalchemy as sa

from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0418"
down_revision = "0417"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for nom in ("jeton_montre", "jeton_avertissement"):
        if "vu_le" not in colonnes_presentes(op.get_bind(), nom):
            continue
        table = sa.table(nom, sa.column("vu_le"))
        op.execute(sa.update(table).where(table.c.vu_le.is_not(None)).values(vu_le=None))


def downgrade() -> None:
    pass

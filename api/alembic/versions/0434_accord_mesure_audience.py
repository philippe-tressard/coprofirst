"""La mesure d'audience ne porte un compte qu'avec son accord : `telemetrie_repondu_le` (#4226)

Un refus déjà posé au profil est une réponse : il se date d'aujourd'hui, et la question n'est
pas reposée. Tous les autres comptes n'ont encore rien répondu : la mesure ne les porte plus
jusqu'à leur Oui. L'historique déjà rattaché n'est pas effacé ici : la réponse en décide, ou
sa durée de conservation. La politique le dit, là où elle est restée identique.

Colonne neuve et nullable : l'image précédente l'ignore, et y lit un refus partout où l'accord
manque (#1757).

Revision ID: 0434
Revises: 0433
"""

import sqlalchemy as sa

from alembic import op

from app.seed.contenus_legaux_accord import PASSAGES
from app.utils import horloge
from app.utils.colonnes_presentes import colonnes_presentes
from app.utils.textes_livres import remplacer_passages

revision = "0434"
down_revision = "0433"
branch_labels = None
depends_on = None

TABLE, COLONNE = "utilisateur", "telemetrie_repondu_le"
POLITIQUE = ("config_site", {"cle": "politique_confidentialite"}, "valeur")

_comptes = sa.table(
    TABLE, sa.column("opt_out_telemetrie", sa.Boolean()), sa.column(COLONNE, sa.DateTime())
)


def upgrade() -> None:
    conn = op.get_bind()
    #  Déjà là (rejeu) : ne pas prendre les comptes « pas encore répondu » pour des refus.
    if COLONNE not in colonnes_presentes(conn, TABLE):
        op.add_column(TABLE, sa.Column(COLONNE, sa.DateTime(), nullable=True))
        refus = _comptes.c.opt_out_telemetrie.is_(True)
        conn.execute(sa.update(_comptes).where(refus).values({COLONNE: horloge.maintenant()}))
        conn.execute(
            sa.update(_comptes)
            .where(_comptes.c.opt_out_telemetrie.isnot(True))
            .values(opt_out_telemetrie=True)
        )
    remplacer_passages(conn, *POLITIQUE, PASSAGES)


def downgrade() -> None:
    conn = op.get_bind()
    remplacer_passages(conn, *POLITIQUE, [(apres, avant) for avant, apres in PASSAGES])
    conn.execute(
        sa.update(_comptes).where(_comptes.c[COLONNE].is_(None)).values(opt_out_telemetrie=False)
    )
    op.drop_column(TABLE, COLONNE)

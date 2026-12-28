"""« Non » devient « anonyme » : compteurs, question reposée une fois, politique à jour (#4287)

`telemetrie_anonyme_le` reste vide pour les réponses déjà données : un ancien « Non » ne compte
rien tant qu'il n'a pas répondu au nouveau texte. Qui a fermé la question sans répondre n'est
pas réinterrogé (#4255). L'image précédente ignore la colonne et la table (#1757).

Revision ID: 0439
Revises: 0438
"""

import sqlalchemy as sa

from alembic import op

from app.seed.contenus_legaux_anonyme import PASSAGES
from app.utils.colonnes_presentes import colonnes_presentes
from app.utils.textes_livres import remplacer_passages

revision = "0439"
down_revision = "0438"
branch_labels = None
depends_on = None

TABLE, COLONNE, COMPTEURS = "utilisateur", "telemetrie_anonyme_le", "compteur_anonyme"
POLITIQUE = ("config_site", {"cle": "politique_confidentialite"}, "valeur")

_comptes = sa.table(
    TABLE, sa.column("telemetrie_repondu_le", sa.DateTime()), sa.column("telemetrie_question")
)


def upgrade() -> None:
    conn = op.get_bind()
    if not sa.inspect(conn).has_table(COMPTEURS):
        op.create_table(
            COMPTEURS,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("jour", sa.String(), nullable=False),
            sa.Column("categorie", sa.String(), nullable=False),
            sa.Column("valeur", sa.String(), nullable=False),
            sa.Column("total", sa.Integer(), nullable=False, server_default="0"),
        )
        op.create_index("ix_compteur_anonyme_jour", COMPTEURS, ["jour"])
    #  Déjà là (rejeu) : ne pas reposer la question à qui a répondu depuis.
    if COLONNE not in colonnes_presentes(conn, TABLE):
        op.add_column(TABLE, sa.Column(COLONNE, sa.DateTime(), nullable=True))
        repondu = _comptes.c.telemetrie_repondu_le.is_not(None)
        conn.execute(sa.update(_comptes).where(repondu).values(telemetrie_question="a_reposer"))
    remplacer_passages(conn, *POLITIQUE, PASSAGES)


def downgrade() -> None:
    inverse = [(apres, avant) for avant, apres in PASSAGES]
    remplacer_passages(op.get_bind(), *POLITIQUE, inverse)
    op.drop_column(TABLE, COLONNE)
    op.drop_table(COMPTEURS)

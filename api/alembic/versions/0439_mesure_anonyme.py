"""« Non » devient « anonyme » : compteurs par jour, et la question reposée une fois (#4287)

`telemetrie_anonyme_le` reste vide pour les réponses déjà données : un ancien « Non » ne compte
rien tant qu'il n'a pas répondu au nouveau texte. Qui a fermé la question sans répondre n'est
pas réinterrogé (#4255). L'image précédente ignore la colonne et la table (#1757).

Revision ID: 0439
Revises: 0438
"""

import sqlalchemy as sa

from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0439"
down_revision = "0438"
branch_labels = None
depends_on = None

TABLE, COLONNE, COMPTEURS = "utilisateur", "telemetrie_anonyme_le", "compteur_anonyme"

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


def downgrade() -> None:
    op.drop_column(TABLE, COLONNE)
    op.drop_table(COMPTEURS)

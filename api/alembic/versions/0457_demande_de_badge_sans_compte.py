"""Une demande de badge peut être à une personne sans compte (#4370)

Le compte devient facultatif, et une colonne neuve garde le nom de qui n'en a pas : l'un ou
l'autre, jamais les deux ni aucun, et la base le tient.

L'image précédente lit les demandes d'un compte comme avant (#1757). Une demande sans compte y
attend, intacte : elle la montre sur le site, la refuse à tout geste, et l'écarte de la liste des
apps publiées (`RELACHEMENTS`, `tests/aides_contractions.py`).

Revision ID: 0457
Revises: 0456
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes, verifications_presentes

revision = "0457"
down_revision = "0456"
branch_labels = None
depends_on = None

TABLE = "commande_acces"
NOM = "demandeur_nom"
UN_SEUL = "ck_commande_acces_demandeur"


def upgrade() -> None:
    if NOM not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column(NOM, sa.String(), nullable=True))
    op.alter_column(TABLE, "user_id", existing_type=sa.Integer(), nullable=True)
    if UN_SEUL not in verifications_presentes(op.get_bind(), TABLE):
        op.create_check_constraint(UN_SEUL, TABLE, "(user_id IS NULL) <> (demandeur_nom IS NULL)")


def downgrade() -> None:
    #  Sans compte, une demande n'a pas de place dans l'ancienne table.
    table = sa.table(TABLE, sa.column("user_id", sa.Integer()))
    op.execute(table.delete().where(table.c.user_id.is_(None)))
    op.drop_constraint(UN_SEUL, TABLE, type_="check")
    op.alter_column(TABLE, "user_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column(TABLE, NOM)

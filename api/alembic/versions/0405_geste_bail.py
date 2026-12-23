"""L'historique des gestes faits sur un bail : la table `geste_bail` (#3974)

Seuls les badges remis ou repris gardaient leur auteur (`remise_acces`, 0398). Créer,
corriger, terminer ou supprimer un bail, remettre une clé ou la dire perdue ne laissait
aucune trace. Table neuve : l'image précédente l'ignore, revenir en arrière reste un
changement d'image (#1757).

Revision ID: 0405
Revises: 0404
"""

import sqlalchemy as sa

from alembic import op

revision = "0405"
down_revision = "0404"
branch_labels = None
depends_on = None

TABLE = "geste_bail"  # identifiant : constante du fichier
INDEXEES = ("bail_id", "lot_id", "acteur_id", "bailleur_id", "locataire_id")


def _compte(nom: str) -> sa.Column:
    return sa.Column(nom, sa.Integer(), sa.ForeignKey("utilisateur.id"), nullable=True)


def upgrade() -> None:
    if TABLE in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bail_id", sa.Integer(), nullable=False),
        sa.Column("lot_id", sa.Integer(), nullable=False),
        sa.Column("geste", sa.String(length=20), nullable=False),
        sa.Column("objet", sa.String(), nullable=True),
        sa.Column("changements", sa.String(), nullable=True),
        _compte("acteur_id"),
        _compte("bailleur_id"),
        _compte("locataire_id"),
        sa.Column("le", sa.DateTime(), nullable=False),
    )
    for colonne in INDEXEES:
        op.create_index(f"ix_{TABLE}_{colonne}", TABLE, [colonne])


def downgrade() -> None:
    for colonne in INDEXEES:
        op.drop_index(f"ix_{TABLE}_{colonne}", table_name=TABLE)
    op.drop_table(TABLE)

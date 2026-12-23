"""Qui a remis ou rendu un badge, et quand : la table `remise_acces` (#3934)

Le conseil confie les Vigik et les télécommandes du lot au locataire tant que le lot
n'a pas de copropriétaire inscrit ; le copropriétaire, ensuite, en décide seul. La
colonne `modifie_par_id` du badge ne garde que le dernier geste : chaque remise et
chaque retour s'écrit ici, avec son auteur. Table neuve : l'image précédente l'ignore,
revenir en arrière reste un changement d'image (#1757).

Revision ID: 0399
Revises: 0395

⚠️ Numéro réservé par la coordination (#3851 prend 0396-0397, le plan des lots 0398) :
`down_revision` suit la tête de `dev` au moment de la fusion.
"""

import sqlalchemy as sa

from alembic import op

revision = "0399"
down_revision = "0395"
branch_labels = None
depends_on = None

TABLE = "remise_acces"  # identifiant : constante du fichier
INDEX = {
    "ix_remise_acces_objet_id": ["objet_id"],
    "ix_remise_acces_bail_id": ["bail_id"],
    "ix_remise_acces_acteur_id": ["acteur_id"],
}


def upgrade() -> None:
    if TABLE in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("type_acces", sa.String(length=20), nullable=False),
        sa.Column("objet_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("bail_id", sa.Integer(), nullable=True),
        sa.Column("geste", sa.String(length=10), nullable=False),
        sa.Column("acteur_id", sa.Integer(), sa.ForeignKey("utilisateur.id"), nullable=True),
        sa.Column("le", sa.DateTime(), nullable=False),
    )
    for nom, colonnes in INDEX.items():
        op.create_index(nom, TABLE, colonnes)


def downgrade() -> None:
    for nom in INDEX:
        op.drop_index(nom, table_name=TABLE)
    op.drop_table(TABLE)

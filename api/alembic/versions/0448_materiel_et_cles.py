"""Le matériel et les clés de la copropriété : deux tables neuves (#4362)

`objet_commun` porte la clé ou le matériel, `detention_objet` chaque exemplaire sorti. Vides :
l'image précédente les ignore, revenir en arrière reste un changement d'image (#1757).

Revision ID: 0448
Revises: 0447
"""

import sqlalchemy as sa

from alembic import op

revision = "0448"
down_revision = "0447"
branch_labels = None
depends_on = None

OBJET, DETENTION = "objet_commun", "detention_objet"  # constantes du fichier


def _compte(nom: str) -> sa.Column:
    return sa.Column(nom, sa.Integer(), sa.ForeignKey("utilisateur.id"), nullable=True, index=True)


def upgrade() -> None:
    presentes = sa.inspect(op.get_bind()).get_table_names()
    if OBJET not in presentes:
        op.create_table(
            OBJET,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("nature", sa.String(length=10), nullable=False),
            sa.Column("repere", sa.String(length=20), nullable=False, unique=True),
            sa.Column("libelle", sa.String(length=120), nullable=False),
            sa.Column("quantite", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("perdus", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("perimetre_cible", sa.String(), nullable=True),
            sa.Column("rangement", sa.String(length=200), nullable=False),
            sa.Column("en_panne", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("note", sa.String(length=1000), nullable=True),
            sa.Column("photos_urls", sa.String(), nullable=False, server_default="[]"),
            sa.Column("vu_le", sa.DateTime(), nullable=True),
            _compte("vu_par_id"),
            sa.Column("archive_manuel", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("cree_le", sa.DateTime(), nullable=False),
            sa.Column("modifie_le", sa.DateTime(), nullable=True),
        )
    if DETENTION not in presentes:
        op.create_table(
            DETENTION,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "objet_id",
                sa.Integer(),
                sa.ForeignKey(f"{OBJET}.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            _compte("detenteur_id"),
            sa.Column(
                "prestataire_id",
                sa.Integer(),
                sa.ForeignKey("prestataire.id"),
                nullable=True,
                index=True,
            ),
            sa.Column("fonction", sa.String(), nullable=True),
            sa.Column("nom", sa.String(), nullable=True),
            sa.Column("telephone", sa.String(), nullable=True),
            sa.Column("courriel", sa.String(), nullable=True),
            sa.Column("pris_le", sa.DateTime(), nullable=False),
            sa.Column("retour_prevu", sa.Date(), nullable=True),
            sa.Column("rappele_le", sa.DateTime(), nullable=True),
            sa.Column("rendu_le", sa.DateTime(), nullable=True),
            sa.Column("perdu", sa.Boolean(), nullable=False, server_default=sa.false()),
            _compte("saisi_par_id"),
            _compte("rendu_par_id"),
        )


def downgrade() -> None:
    op.drop_table(DETENTION)
    op.drop_table(OBJET)

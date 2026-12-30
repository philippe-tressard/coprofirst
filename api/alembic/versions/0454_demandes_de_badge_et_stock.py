"""Une demande de badge se traite étape par étape, et le conseil compte son stock (#4370)

Deux tables neuves et onze colonnes facultatives sur `commande_acces` : l'image précédente les
ignore, revenir en arrière reste un changement d'image (#1757).

Les télécommandes déjà gardées en réserve dans le registre valent un stock compté : elles viennent
du site de gestion. Les Vigik n'y sont pas — leur stock reste à compter, bâtiment par bâtiment.

Revision ID: 0454
Revises: 0453
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes, tables_presentes

revision = "0454"
down_revision = "0453"
branch_labels = None
depends_on = None

COMMANDE, ETAPE, STOCK = "commande_acces", "etape_demande_acces", "stock_acces"


def _compte(nom: str) -> sa.Column:
    """La base délie elle-même un compte supprimé : l'image précédente ignore ces colonnes, et
    sa suppression échouerait."""
    cle = sa.ForeignKey("utilisateur.id", ondelete="SET NULL")
    return sa.Column(nom, sa.Integer(), cle, nullable=True, index=True)


def _colonnes() -> list[sa.Column]:
    return [
        sa.Column("mouvement_le", sa.DateTime(), nullable=True),
        sa.Column("raison", sa.String(length=20), nullable=True),
        sa.Column("commentaire_cs", sa.String(), nullable=True),
        sa.Column("anciens_objets", sa.String(), nullable=True),
        sa.Column("codes_pris", sa.String(), nullable=True),
        _compte("remis_par_id"),
        sa.Column("remis_par_nom", sa.String(length=120), nullable=True),
        sa.Column("remis_le", sa.Date(), nullable=True),
        sa.Column("remis_lieu", sa.String(length=20), nullable=True),
        sa.Column("bail_id", sa.Integer(), nullable=True),
        sa.Column("montant_centimes", sa.Integer(), nullable=True),
    ]


def upgrade() -> None:
    conn = op.get_bind()
    deja = colonnes_presentes(conn, COMMANDE)
    for colonne in _colonnes():
        if colonne.name not in deja:
            op.add_column(COMMANDE, colonne)

    tables = tables_presentes(conn)
    if ETAPE not in tables:
        op.create_table(
            ETAPE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "commande_id",
                sa.Integer(),
                sa.ForeignKey(f"{COMMANDE}.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("etape", sa.String(length=20), nullable=False),
            sa.Column("fait_le", sa.DateTime(), nullable=False),
            _compte("fait_par_id"),
            sa.UniqueConstraint("commande_id", "etape", name="uq_etape_demande_acces"),
        )
    if STOCK not in tables:
        op.create_table(
            STOCK,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("type_acces", sa.String(length=20), nullable=False),
            sa.Column(
                "batiment_id",
                sa.Integer(),
                sa.ForeignKey("batiment.id", ondelete="CASCADE"),
                nullable=True,
                index=True,
            ),
            sa.Column("initialise_le", sa.DateTime(), nullable=False),
            sa.Column("alerte_le", sa.DateTime(), nullable=True),
            sa.Column("envoye_le", sa.DateTime(), nullable=True),
            sa.UniqueConstraint(
                "type_acces",
                "batiment_id",
                name="uq_stock_acces",
                postgresql_nulls_not_distinct=True,
            ),
        )
        conn.execute(
            sa.text(
                "INSERT INTO stock_acces (type_acces, batiment_id, initialise_le) "
                "SELECT 'telecommande', NULL, now() AT TIME ZONE 'utc' WHERE EXISTS ("
                "  SELECT 1 FROM telecommande WHERE lot_id IS NULL AND user_id IS NULL "
                "  AND prestataire_id IS NULL AND statut = 'actif')"
            )
        )


def downgrade() -> None:
    op.drop_table(STOCK)
    op.drop_table(ETAPE)
    for colonne in reversed(_colonnes()):
        op.drop_column(COMMANDE, colonne.name)

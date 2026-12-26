"""La vente d'un lot : les tables `vente`, `vente_lot` et `vente_partie` (#4129)

Tables neuves : l'image précédente les ignore, revenir en arrière reste un changement
d'image (#1757).

Revision ID: 0424
Revises: 0423
"""

import sqlalchemy as sa

from alembic import op

revision = "0424"
down_revision = "0423"
branch_labels = None
depends_on = None

#: Table → ses colonnes indexées ; dans l'ordre où elles se créent.
INDEXEES = {
    "vente": ("enregistree_par_id", "annulee_par_id"),
    "vente_lot": ("vente_id", "lot_id"),
    "vente_partie": ("vente_id", "compte_id"),
}


def _cle(nom: str, cible: str, *, vide: bool) -> sa.Column:
    return sa.Column(nom, sa.Integer(), sa.ForeignKey(cible), nullable=vide)


def _colonnes(table: str) -> list[sa.Column]:
    if table == "vente":
        return [
            sa.Column("date_vente", sa.Date(), nullable=False),
            sa.Column("enregistree_le", sa.DateTime(), nullable=False),
            _cle("enregistree_par_id", "utilisateur.id", vide=True),
            sa.Column("annulee_le", sa.DateTime(), nullable=True),
            _cle("annulee_par_id", "utilisateur.id", vide=True),
        ]
    if table == "vente_lot":
        return [_cle("vente_id", "vente.id", vide=False), _cle("lot_id", "lot.id", vide=False)]
    return [
        _cle("vente_id", "vente.id", vide=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        _cle("compte_id", "utilisateur.id", vide=True),
        sa.Column("nom", sa.String(length=120), nullable=True),
        sa.Column("prenom", sa.String(length=120), nullable=True),
    ]


def upgrade() -> None:
    presentes = sa.inspect(op.get_bind()).get_table_names()
    for table, indexees in INDEXEES.items():
        if table in presentes:
            continue
        op.create_table(
            table, sa.Column("id", sa.Integer(), primary_key=True), *_colonnes(table)
        )
        for colonne in indexees:
            op.create_index(f"ix_{table}_{colonne}", table, [colonne])


def downgrade() -> None:
    for table in reversed(INDEXEES):
        op.drop_table(table)

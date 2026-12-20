"""Un bail peut n'avoir aucun bailleur inscrit : le locataire arrivant que saisit le CS (#3778).

Le conseil syndical enregistre le locataire qui vient d'emménager, souvent sur le lot
d'un copropriétaire qui n'a pas de compte. Le bail se rattache alors au lot seul ;
le copropriétaire le reprend le jour où il est rattaché à ce lot
(`utils/bailleur_du_lot.adopter_baux_sans_bailleur`).

Un RELÂCHEMENT seul (#1757) : `location_bail.bailleur_id` devient nullable. La version
précédente du code n'écrit jamais de vide. ⚠️ Après un retour arrière, elle relirait
les baux sans bailleur posés depuis : `tous-les-baux` les servirait avec un vide que
son schéma refuse. Un retour arrière se fait donc AVEC la suppression de ces baux, ou
pas du tout ; `downgrade` refuse tant qu'il en reste.

Revision ID: 0376
Revises: 0375
"""

import sqlalchemy as sa
from alembic import op

revision = "0376"
down_revision = "0375"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("location_bail", "bailleur_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    restants = (
        op.get_bind()
        .execute(sa.text("select count(*) from location_bail where bailleur_id is null"))
        .scalar()
    )
    if restants:
        raise RuntimeError(
            f"{restants} bail(s) sans bailleur : les rattacher ou les supprimer avant le retour"
        )
    op.alter_column("location_bail", "bailleur_id", existing_type=sa.Integer(), nullable=False)

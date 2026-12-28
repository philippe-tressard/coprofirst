"""D'où une session a été ouverte, et la revue des moyens d'entrer après une réinitialisation (#4231).

- `refresh_token.origine` : `site` ou `app`, écrite à l'ouverture. Vide sur les sessions déjà
  ouvertes : leur origine est inconnue, et se juge comme le site.
- `utilisateur.moyens_a_revoir` : faux pour tous. La question ne se pose qu'aux prochaines
  réinitialisations.

Ajout seul : la version précédente du code ignore les deux colonnes (#1757).

Revision ID: 0436
Revises: 0435
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0436"
down_revision = "0435"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "origine" not in colonnes_presentes(bind, "refresh_token"):
        op.add_column("refresh_token", sa.Column("origine", sa.String(), nullable=True))
    if "moyens_a_revoir" not in colonnes_presentes(bind, "utilisateur"):
        op.add_column(
            "utilisateur",
            sa.Column("moyens_a_revoir", sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade() -> None:
    op.drop_column("utilisateur", "moyens_a_revoir")
    op.drop_column("refresh_token", "origine")

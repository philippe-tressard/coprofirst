"""Le courriel et le téléphone d'un locataire s'effacent à la fin de son bail (#3778).

Arbitré le 21/12/2026 (option 2, minimisation des données) : à la fin du bail, le
courriel et le téléphone saisis ne servent plus ; le nom et le prénom restent pour
l'historique du lot et la passation des badges. Le code efface désormais à la fin du
bail (`utils/locataire_du_bail.effacer_contact`) ; cette migration rattrape les baux
déjà terminés. Idempotente : un second passage ne trouve plus rien.

Compatible avec la version précédente du code, qui lit ces champs comme facultatifs.
Le retour arrière ne rend pas ce qui est effacé : c'est le but.

Revision ID: 0380
Revises: 0379
"""

from alembic import op
from sqlalchemy import text

revision = "0380"
down_revision = "0379"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        text(
            "UPDATE location_bail SET locataire_email = NULL, locataire_telephone = NULL "
            "WHERE CAST(statut AS TEXT) = :termine "
            "AND (locataire_email IS NOT NULL OR locataire_telephone IS NOT NULL)"
        ).bindparams(termine="termine")
    )


def downgrade() -> None:
    """Rien à rendre : l'effacement est voulu."""

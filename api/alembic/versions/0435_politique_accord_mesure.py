"""La politique dit l'accord à la mesure d'audience (#4226)

Chaque passage se remplace pour lui-même, là où il est resté identique ; un passage réécrit
par la copropriété reste le sien.

Revision ID: 0435
Revises: 0434
"""

from alembic import op

from app.seed.contenus_legaux_accord import PASSAGES_GABARIT, PASSAGES_SITE
from app.utils.textes_livres import lire_texte, remplacer_passages

revision = "0435"
down_revision = "0434"
branch_labels = None
depends_on = None

POLITIQUE = ("config_site", {"cle": "politique_confidentialite"}, "valeur")


def _passages(conn):
    """Ceux de 5hostachy.fr si le texte servi nomme la « télémétrie d'usage », sinon ceux du
    gabarit."""
    servi = lire_texte(conn, *POLITIQUE) or ""
    return PASSAGES_SITE if "<strong>Télémétrie d'usage</strong>" in servi else PASSAGES_GABARIT


def upgrade() -> None:
    conn = op.get_bind()
    remplacer_passages(conn, *POLITIQUE, _passages(conn))


def downgrade() -> None:
    conn = op.get_bind()
    inverse = [(apres, avant) for avant, apres in _passages(conn)]
    remplacer_passages(conn, *POLITIQUE, inverse)

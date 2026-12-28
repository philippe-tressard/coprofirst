"""La politique dit que la suppression du compte est immédiate

La phrase se remplace là où elle est restée identique ; réécrite par la copropriété,
elle reste la sienne.

Revision ID: 0439
Revises: 0438
"""

from alembic import op

from app.seed.contenus_legaux_suppression import (
    DROITS_DEPUIS_LE_PROFIL,
    DROITS_DEPUIS_LE_PROFIL_0332,
)
from app.utils.textes_livres import lire_texte, remplacer_passages

revision = "0439"
down_revision = "0438"
branch_labels = None
depends_on = None

POLITIQUE = ("config_site", {"cle": "politique_confidentialite"}, "valeur")


def _passages(conn, avant: str, apres: str) -> list[tuple[str, str]]:
    """La phrase telle qu'écrite, puis telle que l'éditeur la réenregistre (`&nbsp;`)."""
    servi = lire_texte(conn, *POLITIQUE) or ""
    editeur = avant.replace("\xa0", "&nbsp;")
    return [(editeur if editeur in servi else avant, apres)]


def upgrade() -> None:
    conn = op.get_bind()
    passages = _passages(conn, DROITS_DEPUIS_LE_PROFIL_0332, DROITS_DEPUIS_LE_PROFIL)
    remplacer_passages(conn, *POLITIQUE, passages)


def downgrade() -> None:
    conn = op.get_bind()
    passages = _passages(conn, DROITS_DEPUIS_LE_PROFIL, DROITS_DEPUIS_LE_PROFIL_0332)
    remplacer_passages(conn, *POLITIQUE, passages)

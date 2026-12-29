"""La politique dit que l'alerte d'un dossier urgent part aussi vers un téléphone (#4325).

Elle disait que seule l'alerte d'une actualité urgente y partait : faux dès que le conseil est
alerté d'un dossier urgent. Sous l'ancre exacte — un texte que l'administrateur a réécrit ne
change pas. Donnée seule : l'image précédente lit la même clé (#1757).

Revision ID: 0444
Revises: 0443
"""

from alembic import op

from app.seed.contenus_legaux_notifications import ALERTE_DOSSIER
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0444"
down_revision = "0443"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _passer(passages) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for avant, servi in passages:
        avant, servi = selon_forme_servie(texte, avant), selon_forme_servie(texte, servi)
        remplacer_passage(conn, TABLE, CLE, COLONNE, avant, servi)


def upgrade() -> None:
    _passer(ALERTE_DOSSIER)


def downgrade() -> None:
    _passer((servi, avant) for avant, servi in ALERTE_DOSSIER)

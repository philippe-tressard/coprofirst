"""La politique dit combien de temps le site garde le code qui connecte l'app (#4108).

La puce se pose sous celle des jetons de rafraîchissement, sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0423
Revises: 0422
"""

from alembic import op

from app.seed.contenus_legaux_conservation import CODE_CONNEXION_APP, JETONS_RAFRAICHISSEMENT
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0423"
down_revision = "0422"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _passages(texte: str) -> tuple[str, str]:
    """La puce des jetons, seule puis suivie de la neuve, sous la forme du texte servi."""
    avant = selon_forme_servie(texte, JETONS_RAFRAICHISSEMENT)
    return avant, avant + selon_forme_servie(texte, CODE_CONNEXION_APP)


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    avant, servi = _passages(texte)
    if servi not in texte:  # rejouée, elle n'écrit rien de plus
        remplacer_passage(conn, TABLE, CLE, COLONNE, avant, servi)


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    avant, servi = _passages(texte)
    remplacer_passage(conn, TABLE, CLE, COLONNE, servi, avant)

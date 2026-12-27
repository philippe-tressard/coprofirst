"""La politique dit la fermeture du compte après un départ (#4132).

Un passage, après celui de l'arrivée déclarée (0427), sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0429
Revises: 0428
"""

from alembic import op

from app.seed.contenus_legaux_depart import PASSAGES_DEPART
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0429"
down_revision = "0428"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _forme(texte: str, passage: str) -> str:
    """Le passage sous la forme du texte servi, puce par puce."""
    puces = [f"{p}</li>" for p in passage.split("</li>") if p] if "</li>" in passage else [passage]
    return "".join(selon_forme_servie(texte, p) for p in puces)


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for avant, servi in PASSAGES_DEPART:
        avant, servi = _forme(texte, avant), _forme(texte, servi)
        if servi not in texte:  # rejouée, elle n'écrit rien de plus
            remplacer_passage(conn, TABLE, CLE, COLONNE, avant, servi)


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    for avant, servi in PASSAGES_DEPART:
        remplacer_passage(conn, TABLE, CLE, COLONNE, _forme(texte, servi), _forme(texte, avant))

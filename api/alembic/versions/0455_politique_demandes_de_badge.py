"""La politique dit ce qu'une demande de badge garde, et qui le lit (#4370).

Deux passages (`seed/contenus_legaux_badges`) : ce qui est collecté, la durée. Chacun sous
l'ancre exacte de sa voisine : un texte que l'administrateur a réécrit ne change pas, et le
journal dit combien ont été posés. Donnée seule : l'image précédente lit la même clé (#1757).

Revision ID: 0455
Revises: 0454
"""

import logging

from alembic import op

from app.seed.contenus_legaux_badges import PASSAGES_DEMANDES
from app.utils.textes_livres import lire_texte, remplacer_passages

revision = "0455"
down_revision = "0454"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

journal = logging.getLogger("alembic.0455")


def upgrade() -> None:
    conn = op.get_bind()
    if not lire_texte(conn, TABLE, CLE, COLONNE):
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    faits = remplacer_passages(conn, TABLE, CLE, COLONNE, PASSAGES_DEMANDES)
    if faits != len(PASSAGES_DEMANDES):
        journal.warning("politique : %s passage(s) posé(s) sur %s", faits, len(PASSAGES_DEMANDES))


def downgrade() -> None:
    inverses = [(apres, avant) for avant, apres in PASSAGES_DEMANDES]
    remplacer_passages(op.get_bind(), TABLE, CLE, COLONNE, inverses)

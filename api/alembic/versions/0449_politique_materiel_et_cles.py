"""La politique dit qui a une clé ou un matériel de la copropriété (#4362).

Trois passages (`seed/contenus_legaux_materiel`) : ce qui est collecté, la base légale, la
durée. Chacun sous l'ancre exacte de sa voisine : un texte que l'administrateur a réécrit ne
change pas, et le journal dit combien ont été posés. Donnée seule : l'image précédente lit la
même clé (#1757).

Revision ID: 0449
Revises: 0448
"""

import logging

from alembic import op

from app.seed.contenus_legaux_materiel import PASSAGES_MATERIEL
from app.utils.textes_livres import lire_texte, remplacer_passages

revision = "0449"
down_revision = "0448"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

journal = logging.getLogger("alembic.0449")


def upgrade() -> None:
    conn = op.get_bind()
    if not lire_texte(conn, TABLE, CLE, COLONNE):
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    faits = remplacer_passages(conn, TABLE, CLE, COLONNE, PASSAGES_MATERIEL)
    if faits != len(PASSAGES_MATERIEL):
        journal.warning("politique : %s passage(s) posé(s) sur %s", faits, len(PASSAGES_MATERIEL))


def downgrade() -> None:
    inverses = [(apres, avant) for avant, apres in PASSAGES_MATERIEL]
    remplacer_passages(op.get_bind(), TABLE, CLE, COLONNE, inverses)

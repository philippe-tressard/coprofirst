"""La politique dit qu'une demande de badge peut être à une personne sans compte (#4370).

Deux phrases (`seed/contenus_legaux_badges`) : son nom est noté et elle ne reçoit rien ; la demande
s'efface un an après sa fin. Chacune après l'ancre exacte de sa puce : un texte que l'administrateur
a réécrit ne change pas, et le journal dit combien ont été posées. Donnée seule : l'image précédente
lit la même clé (#1757).

Revision ID: 0458
Revises: 0457
"""

import logging

from alembic import op

from app.seed.contenus_legaux_badges import PASSAGES_SANS_COMPTE
from app.utils.textes_livres import lire_texte, remplacer_passages

revision = "0458"
down_revision = "0457"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

journal = logging.getLogger("alembic.0458")


def upgrade() -> None:
    conn = op.get_bind()
    if not lire_texte(conn, TABLE, CLE, COLONNE):
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    faits = remplacer_passages(conn, TABLE, CLE, COLONNE, PASSAGES_SANS_COMPTE)
    if faits != len(PASSAGES_SANS_COMPTE):
        journal.warning("politique : %s passage(s) posé(s) sur %s", faits, len(PASSAGES_SANS_COMPTE))


def downgrade() -> None:
    inverses = [(apres, avant) for avant, apres in PASSAGES_SANS_COMPTE]
    remplacer_passages(op.get_bind(), TABLE, CLE, COLONNE, inverses)

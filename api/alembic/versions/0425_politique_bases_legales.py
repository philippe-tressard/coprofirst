"""La politique nomme l'intérêt légitime poursuivi, y compris pour les échanges (#3303).

Trois lignes du point 3, chacune remplacée si elle est restée identique — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0425
Revises: 0424
"""

from alembic import op

from app.seed.contenus_legaux_bases import BASES_LEGALES
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0425"
down_revision = "0424"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _poser(paires) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for avant, apres in paires:
        formes = (selon_forme_servie(texte, p) for p in (avant, apres))
        remplacer_passage(conn, TABLE, CLE, COLONNE, *formes)


def upgrade() -> None:
    _poser(BASES_LEGALES)


def downgrade() -> None:
    _poser((apres, avant) for avant, apres in BASES_LEGALES)

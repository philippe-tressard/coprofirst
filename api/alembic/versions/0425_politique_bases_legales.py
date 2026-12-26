"""La politique nomme l'intérêt légitime poursuivi, y compris pour les échanges (#3303).

Trois lignes du point 3, chacune remplacée si elle est restée identique, et le droit
d'opposition en paragraphe à la fin du point 6, sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0425
Revises: 0424
"""

from alembic import op

from app.seed.contenus_legaux_bases import BASES_LEGALES, FIN_DES_DROITS, OPPOSITION
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0425"
down_revision = "0424"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _formes(conn, *passages: str) -> list[str]:
    texte = lire_texte(conn, TABLE, CLE, COLONNE) or ""
    return [selon_forme_servie(texte, p) for p in passages]


def upgrade() -> None:
    conn = op.get_bind()
    for avant, apres in BASES_LEGALES:
        remplacer_passage(conn, TABLE, CLE, COLONNE, *_formes(conn, avant, apres))
    inserer_apres(conn, TABLE, CLE, COLONNE, *_formes(conn, FIN_DES_DROITS, OPPOSITION))


def downgrade() -> None:
    conn = op.get_bind()
    ancre, ajout = _formes(conn, FIN_DES_DROITS, OPPOSITION)
    remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + ajout, ancre)
    for avant, apres in BASES_LEGALES:
        remplacer_passage(conn, TABLE, CLE, COLONNE, *_formes(conn, apres, avant))

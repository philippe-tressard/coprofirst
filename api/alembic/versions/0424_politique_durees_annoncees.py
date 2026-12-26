"""La politique dit cinq durées que la purge appliquait sans les annoncer (#4112).

Trois puces sous « Historique des envois de courriels », sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0424
Revises: 0423
"""

from alembic import op

from app.seed.contenus_legaux import CONSERVATION_COURRIELS
from app.seed.contenus_legaux_durees import DUREES_ANNONCEES
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0424"
down_revision = "0423"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _ancre_et_puces(texte: str) -> tuple[str, str]:
    """La puce des courriels et les trois neuves, sous la forme du texte servi."""
    ancre = selon_forme_servie(texte, CONSERVATION_COURRIELS + "</li>")
    return ancre, "".join(selon_forme_servie(texte, puce) for puce in DUREES_ANNONCEES)


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    inserer_apres(conn, TABLE, CLE, COLONNE, *_ancre_et_puces(texte))


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    ancre, puces = _ancre_et_puces(texte)
    remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + puces, ancre)

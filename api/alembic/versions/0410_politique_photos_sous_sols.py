"""La politique dit les photos des sous-sols (#3856).

La table `plan_photo` (0409) garde des photos où une plaque peut se lire : une puce le dit,
après celle des photos déposées. Insertion sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même
clé (#1757).

Revision ID: 0410
Revises: 0409
"""

from alembic import op

from app.seed.contenus_legaux_photos import PHOTOS_PIECES_JOINTES, PHOTOS_SOUS_SOLS
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0410"
down_revision = "0409"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _formes(conn) -> tuple[str, str] | None:
    """L'ancre et l'ajout, sous la forme du texte servi. Rien en base : le gabarit est servi,
    et il porte déjà la rédaction."""
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return None
    return (
        selon_forme_servie(texte, PHOTOS_PIECES_JOINTES),
        selon_forme_servie(texte, PHOTOS_SOUS_SOLS),
    )


def upgrade() -> None:
    conn = op.get_bind()
    if formes := _formes(conn):
        inserer_apres(conn, TABLE, CLE, COLONNE, *formes)


def downgrade() -> None:
    conn = op.get_bind()
    if formes := _formes(conn):
        ancre, ajout = formes
        remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + ajout, ancre)

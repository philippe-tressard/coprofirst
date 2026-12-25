"""La politique dit le commentaire laissé sur une location (#4055).

« Historique des baux » disait qu'aucun texte n'y entre : le locataire, le bailleur et le
conseil peuvent désormais y laisser un commentaire. Remplacement exact de la puce posée par
la 0407 — un texte que l'administrateur a réécrit ne change pas. Données seules : l'image
précédente lit la même clé (#1757).

Revision ID: 0412
Revises: 0411
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_HISTORIQUE_BAUX,
    CONSERVATION_HISTORIQUE_LOCATIONS,
)
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0412"
down_revision = "0411"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _remplacer(avant: str, apres: str) -> None:
    conn = op.get_bind()
    #  Rien en base : le gabarit est servi, et il porte déjà la rédaction.
    if texte := lire_texte(conn, TABLE, CLE, COLONNE):
        formes = (selon_forme_servie(texte, avant), selon_forme_servie(texte, apres))
        remplacer_passage(conn, TABLE, CLE, COLONNE, *formes)


def upgrade() -> None:
    _remplacer(CONSERVATION_HISTORIQUE_BAUX, CONSERVATION_HISTORIQUE_LOCATIONS)


def downgrade() -> None:
    _remplacer(CONSERVATION_HISTORIQUE_LOCATIONS, CONSERVATION_HISTORIQUE_BAUX)

"""La politique dit la conservation de l'historique des baux (#3974).

« 5. Conservation » disait celle des baux, pas celle des gestes qu'on y fait : la table
`geste_bail` (0406) les garde trois ans après la fin du bail. La puce s'ajoute sous celle
des baux, par un remplacement exact — un texte que l'administrateur a réécrit ne change pas.
Données seules : l'image précédente lit la même clé (#1757).

Revision ID: 0407
Revises: 0406
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import CONSERVATION_BAUX_FIN, CONSERVATION_HISTORIQUE_BAUX
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0407"
down_revision = "0406"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _appliquer(avant: str, apres: str) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    remplacer_passage(
        conn,
        TABLE,
        CLE,
        COLONNE,
        selon_forme_servie(texte, avant),
        selon_forme_servie(texte, apres),
    )


AVEC_HISTORIQUE = CONSERVATION_BAUX_FIN + CONSERVATION_HISTORIQUE_BAUX


def upgrade() -> None:
    _appliquer(CONSERVATION_BAUX_FIN, AVEC_HISTORIQUE)


def downgrade() -> None:
    _appliquer(AVEC_HISTORIQUE, CONSERVATION_BAUX_FIN)

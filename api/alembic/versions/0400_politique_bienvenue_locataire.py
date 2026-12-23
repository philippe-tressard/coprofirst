"""La politique dit le message de bienvenue que le conseil publie, et le groupe (#3935).

« 4. Destinataires » disait l'annonce d'arrivée lue dans l'application. Le conseil syndical
peut désormais la publier pour un locataire sans compte, et l'envoyer au groupe de
messagerie de la résidence : la phrase le dit (`seed/contenus_legaux_destinataires`), par un
remplacement exact — un texte que l'administrateur a réécrit ne change pas. Données seules :
l'image précédente lit les mêmes clés (#1757).

Revision ID: 0400
Revises: 0399
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import ANNONCE_ARRIVEE, ANNONCE_ARRIVEE_DU_CONSEIL
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0400"
down_revision = "0399"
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


def upgrade() -> None:
    _appliquer(ANNONCE_ARRIVEE, ANNONCE_ARRIVEE_DU_CONSEIL)


def downgrade() -> None:
    _appliquer(ANNONCE_ARRIVEE_DU_CONSEIL, ANNONCE_ARRIVEE)

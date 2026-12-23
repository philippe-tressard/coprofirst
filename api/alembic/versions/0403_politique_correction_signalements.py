"""La politique dit que le robot de l'éditeur prépare aussi la correction des bugs (#3735).

Elle disait les signalements lus par un modèle d'Anthropic « pour trier » ; depuis le palier 2
du robot, le même modèle prépare le correctif d'un bug réel. Un remplacement exact dans le
texte servi (`seed/contenus_legaux_signalements`) — le passage n'a ni balise ni espace
insécable, il se lit pareil sous la forme du gabarit et sous celle de l'éditeur — : un texte
que l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même
clé (#1757).

Revision ID: 0403
Revises: 0400
"""

from alembic import op

from app.seed.contenus_legaux_signalements import FINALITE_TRI, FINALITE_TRI_ET_CORRECTION
from app.utils.textes_livres import remplacer_passage

revision = "0403"
down_revision = "0400"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def upgrade() -> None:
    remplacer_passage(
        op.get_bind(), TABLE, CLE, COLONNE, FINALITE_TRI, FINALITE_TRI_ET_CORRECTION
    )


def downgrade() -> None:
    remplacer_passage(
        op.get_bind(), TABLE, CLE, COLONNE, FINALITE_TRI_ET_CORRECTION, FINALITE_TRI
    )

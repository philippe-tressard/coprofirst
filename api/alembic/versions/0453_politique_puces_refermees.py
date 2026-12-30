"""La politique servie referme deux puces, sans un mot de changé (#4371).

La 0407 remplaçait une puce par deux puces collées, et l'habillage de l'éditeur n'en traitait
qu'une : le paragraphe de la première ne se fermait pas, celui de la seconde se fermait sans
s'être ouvert. L'aide est corrigée depuis #4362 ; ici, le texte qu'elle avait déjà écrit.

Le passage visé commence au `<li><p>` de la première puce : un texte bien formé — le gabarit, sa
forme de l'éditeur, une installation neuve — ne le contient pas, et ne change pas. Donnée seule :
l'image précédente lit la même clé (#1757).

Revision ID: 0453
Revises: 0450
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import CONSERVATION_BAUX_FIN
from app.utils.textes_livres import forme_editeur, remplacer_passage

revision = "0453"
down_revision = "0450"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

PREMIERE = forme_editeur(CONSERVATION_BAUX_FIN).removesuffix("</p></li>")
SECONDE = "Historique des baux"
SERVI = f"{PREMIERE}</li><li>{SECONDE}"
REPARE = f"{PREMIERE}</p></li><li><p>{SECONDE}"


def upgrade() -> None:
    remplacer_passage(op.get_bind(), TABLE, CLE, COLONNE, SERVI, REPARE)


def downgrade() -> None:
    remplacer_passage(op.get_bind(), TABLE, CLE, COLONNE, REPARE, SERVI)

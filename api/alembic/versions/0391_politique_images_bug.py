"""La politique dit que les images d'un dossier Bug sont décrites par l'assistant (#3735).

Décision de Philippe du 21/12/2026 : l'image ne quitte jamais le site ; l'assistant IA de
la résidence la décrit, et seule la description part chez l'éditeur. Trois passages du
texte servi, LUS dans `seed/contenus_legaux` et `seed/contenus_legaux_signalements` :

1. la puce de l'assistant compte trois transmissions automatiques, plus deux ;
2. elle nomme la troisième (`CAPTURES_BUG`) après la synthèse d'un dossier clos, dans la
   forme de son voisinage — celle du gabarit ou celle de l'éditeur d'Admin › Pages
   légales (`&nbsp;`, 0327) ;
3. la puce de la remontée dit qu'une description des images part (`AJOUT_IMAGES`).

Ancres vérifiées sur le texte servi par la référence le 21/12/2026 : une occurrence
chacune, la puce de la remontée retouchée depuis l'administration — d'où des ancres de
phrase. Un passage reformulé depuis l'administration reste tel quel. Données seules ;
l'image précédente lit les mêmes clés (#1757).

Revision ID: 0391
Revises: 0390
"""

from alembic import op

from app.seed.contenus_legaux_signalements import AJOUT_IMAGES, ANCRE_IMAGES, CAPTURES_BUG
from app.utils.textes_livres import inserer_apres, lire_texte, remplacer_passage

revision = "0391"
down_revision = "0390"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"
CLE = {"cle": "politique_confidentialite"}

DEUX, TROIS = "Deux transmissions sont", "Trois transmissions sont"
#: La fin de la phrase de la synthèse d'un dossier clos (`SYNTHESE_AFFAIRE_CLOSE`).
ANCRE_SYNTHESE = "les autres lecteurs du dossier le voient."


def _captures(texte: str) -> str:
    """La phrase neuve dans la forme du texte servi : `&nbsp;` s'il vient de l'éditeur."""
    return CAPTURES_BUG.replace("\xa0", "&nbsp;") if "&nbsp;" in texte else CAPTURES_BUG


def upgrade() -> None:
    conn = op.get_bind()
    remplacer_passage(conn, TABLE, CLE, COLONNE, DEUX, TROIS)
    texte = lire_texte(conn, TABLE, CLE, COLONNE) or ""
    inserer_apres(conn, TABLE, CLE, COLONNE, ANCRE_SYNTHESE, _captures(texte))
    inserer_apres(conn, TABLE, CLE, COLONNE, ANCRE_IMAGES, AJOUT_IMAGES)


def downgrade() -> None:
    conn = op.get_bind()
    remplacer_passage(conn, TABLE, CLE, COLONNE, ANCRE_IMAGES + AJOUT_IMAGES, ANCRE_IMAGES)
    texte = lire_texte(conn, TABLE, CLE, COLONNE) or ""
    ajout = _captures(texte)
    remplacer_passage(conn, TABLE, CLE, COLONNE, ANCRE_SYNTHESE + ajout, ANCRE_SYNTHESE)
    remplacer_passage(conn, TABLE, CLE, COLONNE, TROIS, DEUX)

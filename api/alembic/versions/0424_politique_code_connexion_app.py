"""La politique dit combien de temps le site garde le code qui connecte l'app (#4108).

La puce se pose sous celle des jetons de rafraîchissement, sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même clé
(#1757).

Revision ID: 0424
Revises: 0423
"""

from alembic import op

from app.seed.contenus_legaux_conservation import CODE_CONNEXION_APP, JETONS_RAFRAICHISSEMENT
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


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    ancre = selon_forme_servie(texte, JETONS_RAFRAICHISSEMENT)
    inserer_apres(
        conn, TABLE, CLE, COLONNE, ancre, selon_forme_servie(texte, CODE_CONNEXION_APP)
    )


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    ancre = selon_forme_servie(texte, JETONS_RAFRAICHISSEMENT)
    puce = selon_forme_servie(texte, CODE_CONNEXION_APP)
    remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + puce, ancre)

"""La politique dit le fichier effacé qui attend sur le serveur de secours (#3878).

Le volume des fichiers n'est pas répliqué : un fichier effacé sur le serveur qui sert
reste sur l'autre jusqu'à ce que celui-ci prenne le relais et rejoue l'effacement
(`utils/effacements`, armé le 22/12/2026 sur l'accord écrit de l'administrateur). La puce
`seed/contenus_legaux_sauvegardes.SERVEUR_DE_SECOURS` s'insère après celle des
sauvegardes, sous la forme du texte servi (`textes_livres.selon_forme_servie`) : un texte
dont la puce des sauvegardes a été réécrite ne change pas. Rejouée, elle n'écrit rien de
plus. Données seules : l'image précédente lit les mêmes clés.

Revision ID: 0395
Revises: 0394
"""

from alembic import op

from app.seed.contenus_legaux_sauvegardes import SAUVEGARDES, SERVEUR_DE_SECOURS
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0395"
down_revision = "0394"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la puce
    ancre = selon_forme_servie(texte, SAUVEGARDES)
    inserer_apres(conn, TABLE, CLE, COLONNE, ancre, selon_forme_servie(texte, SERVEUR_DE_SECOURS))


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    ancre = selon_forme_servie(texte, SAUVEGARDES)
    ajout = selon_forme_servie(texte, SERVEUR_DE_SECOURS)
    remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + ajout, ancre)

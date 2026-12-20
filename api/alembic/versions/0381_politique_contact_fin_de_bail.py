"""La politique dit que le courriel et le téléphone d'un locataire s'effacent à la fin du bail.

#3778, arbitré le 21/12/2026 (option 2, minimisation des données) : à la fin du bail, le
courriel et le téléphone saisis sont effacés, le nom et le prénom restent pour l'historique
du lot. La puce « 5. Durée de conservation » des baux change par un remplacement exact
(`seed/contenus_legaux_destinataires`) : un texte qui ne porte plus la phrase d'avant
(réécrit par l'administrateur) ne change pas.

Deux formes de texte servi, comme la 0379 : celle du gabarit, et celle de l'éditeur
d'Admin › Pages légales. Données seules : l'image précédente lit les mêmes clés (#1757).

Revision ID: 0381
Revises: 0380
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_BAUX_ARRIVANT,
    CONSERVATION_BAUX_FIN,
)
from app.utils.textes_livres import forme_editeur, lire_texte, remplacer_passage

revision = "0381"
down_revision = "0380"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _appliquer(sens: int) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    avant, apres = CONSERVATION_BAUX_ARRIVANT, CONSERVATION_BAUX_FIN
    if "&nbsp;" in texte:
        avant, apres = forme_editeur(avant), forme_editeur(apres)
    if sens < 0:
        avant, apres = apres, avant
    remplacer_passage(conn, TABLE, CLE, COLONNE, avant, apres)


def upgrade() -> None:
    _appliquer(+1)


def downgrade() -> None:
    _appliquer(-1)

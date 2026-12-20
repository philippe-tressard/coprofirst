"""La politique nomme la personne extérieure à qui un badge est confié (#3777).

Deux puces neuves (`seed/contenus_legaux_personnes_exterieures`) : ce qui est collecté,
juste après celle des personnes sans compte (« 2. Données collectées »), et combien de
temps, juste après celle des baux (« 5. Durée de conservation »). Chacune s'insère derrière
sa voisine par un remplacement exact : un texte qui ne porte plus cette voisine (réécrit par
l'administrateur) ne change pas.

Deux formes de texte servi, comme en 0349 : celle du gabarit, et celle de l'éditeur
d'Admin › Pages légales (`&nbsp;`). Données seules : l'image précédente lit les mêmes
clés (#1757).

Revision ID: 0377
Revises: 0376
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import CONSERVATION_BAUX, PERSONNES_SANS_COMPTE
from app.seed.contenus_legaux_personnes_exterieures import (
    CONSERVATION_PERSONNES_EXTERIEURES,
    PERSONNES_EXTERIEURES,
)
from app.utils.textes_livres import forme_editeur, lire_texte, remplacer_passage

revision = "0377"
down_revision = "0376"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _puce(puce: str, editeur: bool) -> str:
    return forme_editeur(puce) if editeur else puce


def _insertions(editeur: bool) -> list[tuple[str, str]]:
    """(voisine, puce neuve) dans la forme du texte servi."""
    return [
        (_puce(PERSONNES_SANS_COMPTE, editeur), _puce(PERSONNES_EXTERIEURES, editeur)),
        (_puce(CONSERVATION_BAUX, editeur), _puce(CONSERVATION_PERSONNES_EXTERIEURES, editeur)),
    ]


def _appliquer(sens: int) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    editeur = "&nbsp;" in texte
    for voisine, neuve in _insertions(editeur):
        avant, apres = voisine, voisine + neuve
        if sens < 0:
            avant, apres = apres, avant
        #  Une puce déjà posée ne se pose pas deux fois (une seconde passe).
        elif neuve in (lire_texte(conn, TABLE, CLE, COLONNE) or ""):
            continue
        remplacer_passage(conn, TABLE, CLE, COLONNE, avant, apres)


def upgrade() -> None:
    _appliquer(+1)


def downgrade() -> None:
    _appliquer(-1)

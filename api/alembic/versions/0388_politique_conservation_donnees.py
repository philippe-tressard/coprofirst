"""La politique dit les durées arbitrées le 21/12/2026 : relances, versements, délégations, présents, imports (#3803).

Cinq puces de « 5. Durée de conservation », insérées après la personne extérieure
(`seed/contenus_legaux_conservation_donnees`). Elles entrent dans le texte servi avec la
purge qui les applique (`utils/conservation_donnees`, rattrapage par la 0387) : jamais
avant, sans quoi la durée annoncée serait fictive. La première déclare aussi les
réponses du syndic aux relances, que la politique taisait.

Deux formes de texte servi, comme la 0384 : celle du gabarit, et celle de l'éditeur
d'Admin › Pages légales. Un texte réécrit dont l'ancre a disparu ne change pas.
Données seules : l'image précédente lit les mêmes clés (#1757).

Revision ID: 0388
Revises: 0387
"""

import re

from alembic import op

from app.seed.contenus_legaux_conservation_donnees import CONSERVATION_DONNEES
from app.seed.contenus_legaux_personnes_exterieures import CONSERVATION_PERSONNES_EXTERIEURES
from app.utils.textes_livres import forme_editeur, inserer_apres, lire_texte, remplacer_passage

revision = "0388"
down_revision = "0387"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _formes(texte: str) -> tuple[str, str]:
    """L'ancre et l'ajout, sous la forme où le texte servi les porte."""
    ancre, ajout = CONSERVATION_PERSONNES_EXTERIEURES, CONSERVATION_DONNEES
    if "&nbsp;" in texte:
        ancre = forme_editeur(ancre)
        ajout = "".join(forme_editeur(p) for p in re.findall(r"<li>.*?</li>", ajout))
    return ancre, ajout


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    ancre, ajout = _formes(texte)
    inserer_apres(conn, TABLE, CLE, COLONNE, ancre, ajout)


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    ancre, ajout = _formes(texte)
    remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + ajout, ancre)

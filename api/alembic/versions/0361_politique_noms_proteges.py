"""La politique de confidentialité nomme les noms protégés du règlement (14/12/2026).

L'administrateur peut saisir les noms de personnes citées dans les actes, pour qu'une
citation du règlement ne les montre qu'à l'administration : une donnée neuve. La phrase
qui la décrit est LUE dans `seed/contenus_legaux_noms_proteges.NOMS_PROTEGES`, posée
juste après celle des questions au règlement (`QUESTION_REGLEMENT`), dans la même entrée.

Le texte servi existe sous deux formes — celle du gabarit, et celle qu'écrit l'éditeur
d'Admin › Pages légales (espaces insécables en `&nbsp;`, 0327) : la phrase se pose dans
la forme de son voisinage. Ancre vérifiée sur le texte servi en production le
14/12/2026 (forme de l'éditeur, une occurrence). Une ancre reformulée depuis
l'administration laisse le texte tel quel. Données seules ; l'image précédente lit les
mêmes clés (#1757).

Revision ID: 0361
Revises: 0360
"""

from alembic import op

from app.seed.contenus_legaux import QUESTION_REGLEMENT
from app.seed.contenus_legaux_noms_proteges import NOMS_PROTEGES
from app.utils.textes_livres import inserer_apres, remplacer_passage

revision = "0361"
down_revision = "0360"
branch_labels = None
depends_on = None

CLE = {"cle": "politique_confidentialite"}


def _formes():
    yield QUESTION_REGLEMENT, NOMS_PROTEGES
    yield QUESTION_REGLEMENT.replace("\xa0", "&nbsp;"), NOMS_PROTEGES.replace("\xa0", "&nbsp;")


def upgrade() -> None:
    for ancre, ajout in _formes():
        inserer_apres(op.get_bind(), "config_site", CLE, "valeur", ancre, ajout)


def downgrade() -> None:
    for ancre, ajout in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", ancre + ajout, ancre)

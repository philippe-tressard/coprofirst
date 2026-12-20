"""La politique dit que les réponses de l'auteur partent aussi chez l'éditeur (#3732).

Le dialogue d'un bug remonté (`utils/remontees_bug/dialogue`) relaie au dépôt privé de
l'éditeur, hébergé par GitHub, les réponses que l'auteur écrit dans son dossier. La puce
« Remontée des bugs à l'éditeur » (0370, 0371) ne le disait pas : elle est remplacée par
sa rédaction neuve, LUE dans `seed/contenus_legaux_signalements`, sous les deux formes du
texte servi — celle du gabarit et celle de l'éditeur d'Admin › Pages légales (0327).

Une puce reformulée depuis l'administration reste telle quelle. Données seules ; l'image
précédente lit les mêmes clés (#1757).

Revision ID: 0374
Revises: 0373
"""

from alembic import op

from app.seed.contenus_legaux_signalements import (
    SIGNALEMENTS_EDITEUR,
    SIGNALEMENTS_EDITEUR_V43,
)
from app.utils.textes_livres import forme_editeur, remplacer_passage

revision = "0374"
down_revision = "0373"
branch_labels = None
depends_on = None

CLE = {"cle": "politique_confidentialite"}


def _formes():
    yield SIGNALEMENTS_EDITEUR_V43, SIGNALEMENTS_EDITEUR
    yield forme_editeur(SIGNALEMENTS_EDITEUR_V43), forme_editeur(SIGNALEMENTS_EDITEUR)


def upgrade() -> None:
    for avant, apres in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", avant, apres)


def downgrade() -> None:
    for avant, apres in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", apres, avant)

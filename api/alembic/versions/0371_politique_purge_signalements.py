"""La politique dit combien de temps un signalement reste chez l'éditeur (#3731).

La puce « Remontée des bugs à l'éditeur » (0370) ne disait aucune durée : aucune purge
n'existait. Le workflow du dépôt privé supprime désormais un ticket
`remontees_bug.contrat.CONSERVATION_JOURS` jours après sa création
(`infra/signalements/purge-signalements.yml`) : la puce entière est remplacée par sa
rédaction neuve, LUE dans `seed/contenus_legaux_signalements`, sous les deux formes du
texte servi — celle du gabarit et celle de l'éditeur d'Admin › Pages légales (0327).

Une puce reformulée depuis l'administration reste telle quelle. Données seules ; l'image
précédente lit les mêmes clés (#1757).

Revision ID: 0371
Revises: 0370
"""

from alembic import op

from app.seed.contenus_legaux_signalements import (
    SIGNALEMENTS_EDITEUR,
    SIGNALEMENTS_EDITEUR_ANCIEN,
)
from app.utils.textes_livres import forme_editeur, remplacer_passage

revision = "0371"
down_revision = "0370"
branch_labels = None
depends_on = None

CLE = {"cle": "politique_confidentialite"}


def _formes():
    yield SIGNALEMENTS_EDITEUR_ANCIEN, SIGNALEMENTS_EDITEUR
    yield forme_editeur(SIGNALEMENTS_EDITEUR_ANCIEN), forme_editeur(SIGNALEMENTS_EDITEUR)


def upgrade() -> None:
    for avant, apres in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", avant, apres)


def downgrade() -> None:
    for avant, apres in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", apres, avant)

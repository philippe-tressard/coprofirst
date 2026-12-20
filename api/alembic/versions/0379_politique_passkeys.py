"""La politique dit ce qu'une passkey fait garder au serveur (#3775).

Une passkey ajoutée au compte (0378) garde sa clé publique, son nom et la date de son
dernier usage ; l'empreinte ou le visage ne quittent pas l'appareil. La puce « Données
techniques » ne nommait que les jetons et la date de connexion : elle est remplacée par
sa rédaction neuve, LUE dans `seed/contenus_legaux_passkeys`, sous les deux formes du
texte servi — celle du gabarit et celle de l'éditeur d'Admin › Pages légales (0327).

Une puce reformulée depuis l'administration reste telle quelle. Données seules ; l'image
précédente lit les mêmes clés (#1757).

Revision ID: 0379
Revises: 0378
"""

from alembic import op

from app.seed.contenus_legaux_passkeys import DONNEES_TECHNIQUES, DONNEES_TECHNIQUES_V47
from app.utils.textes_livres import forme_editeur, remplacer_passage

revision = "0379"
down_revision = "0378"
branch_labels = None
depends_on = None

CLE = {"cle": "politique_confidentialite"}


def _formes():
    yield DONNEES_TECHNIQUES_V47, DONNEES_TECHNIQUES
    yield forme_editeur(DONNEES_TECHNIQUES_V47), forme_editeur(DONNEES_TECHNIQUES)


def upgrade() -> None:
    for avant, apres in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", avant, apres)


def downgrade() -> None:
    for avant, apres in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", apres, avant)

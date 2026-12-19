"""La politique de confidentialité dit la remontée des bugs à l'éditeur (#3736).

Une puce neuve, LUE dans `seed/contenus_legaux_signalements.SIGNALEMENTS_EDITEUR`,
posée après celle des notifications sur téléphone (`NOTIFICATIONS_PUSH`), dernière
des services tiers : ce qui part chez l'éditeur, et chez GitHub qui héberge son dépôt
privé, quand le service `remontee_bugs` est activé.

L'intitulé des services tiers compte ses puces en toutes lettres (#1585) : « Cinq
fonctions » devient « Six fonctions » (`FONCTIONS_TIERS`), l'ancien mot écrit ici
seulement.

Le texte servi existe sous deux formes — celle du gabarit et celle qu'écrit l'éditeur
d'Admin › Pages légales (`<li><p>…&nbsp;…</p></li>`, 0327) : la puce se pose dans la
forme de son voisinage. Ancres vérifiées sur le texte servi en production le
19/12/2026 (forme de l'éditeur, une occurrence chacune). Une ancre reformulée depuis
l'administration laisse le texte tel quel. Données seules ; l'image précédente lit les
mêmes clés (#1757).

Revision ID: 0370
Revises: 0369
"""

from alembic import op

from app.seed.contenus_legaux import FONCTIONS_TIERS
from app.seed.contenus_legaux_notifications import NOTIFICATIONS_PUSH
from app.seed.contenus_legaux_signalements import SIGNALEMENTS_EDITEUR
from app.utils.textes_livres import forme_editeur, inserer_apres, remplacer_passage

revision = "0370"
down_revision = "0369"
branch_labels = None
depends_on = None

CLE = {"cle": "politique_confidentialite"}

#: L'intitulé des services tiers tel que le gabarit l'écrivait jusqu'à la v4.1.
FONCTIONS_TIERS_CINQ = (
    "Cinq fonctions font passer des informations par un service tiers lorsqu'elles sont activées"
)


def _formes():
    yield NOTIFICATIONS_PUSH, SIGNALEMENTS_EDITEUR
    yield forme_editeur(NOTIFICATIONS_PUSH), forme_editeur(SIGNALEMENTS_EDITEUR)


def upgrade() -> None:
    remplacer_passage(
        op.get_bind(), "config_site", CLE, "valeur", FONCTIONS_TIERS_CINQ, FONCTIONS_TIERS
    )
    for ancre, ajout in _formes():
        inserer_apres(op.get_bind(), "config_site", CLE, "valeur", ancre, ajout)


def downgrade() -> None:
    for ancre, ajout in _formes():
        remplacer_passage(op.get_bind(), "config_site", CLE, "valeur", ancre + ajout, ancre)
    remplacer_passage(
        op.get_bind(), "config_site", CLE, "valeur", FONCTIONS_TIERS, FONCTIONS_TIERS_CINQ
    )

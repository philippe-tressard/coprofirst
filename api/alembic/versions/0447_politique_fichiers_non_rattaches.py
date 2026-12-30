"""La politique dit que les fichiers envoyés et jamais rattachés sont supprimés (#4233).

Une puce à la fin de « 5. Durée de conservation », et **seulement sur la référence** : c'est la
seule installation où l'effacement tourne (`effacement_non_rattaches`, même question :
`installation.est_reference`). Sous l'ancre exacte : absente, rien ne s'écrit et le journal le
dit. Donnée seule : l'image précédente lit la même clé (#1757).

Sans texte en base, la page sert celui du dépôt, qui ne porte pas la phrase : rien ne s'écrit non
plus — recopier le gabarit en base le figerait —, et le journal le dit.

Revision ID: 0447
Revises: 0446
"""

import logging

from alembic import op

from app.seed.contenus_legaux_fichiers import AVANT_FICHIER_NON_RATTACHE, FICHIER_NON_RATTACHE
from app.utils import installation
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0447"
down_revision = "0446"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

journal = logging.getLogger("alembic.0447")


def upgrade() -> None:
    if not installation.est_reference():
        return  # l'effacement n'y tourne pas : la phrase y serait fausse
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        journal.warning("politique : aucun texte en base, la phrase des fichiers n'est pas posée")
        return
    puce = selon_forme_servie(texte, FICHIER_NON_RATTACHE)
    if puce in texte:
        return
    ancre = selon_forme_servie(texte, AVANT_FICHIER_NON_RATTACHE)
    if not inserer_apres(conn, TABLE, CLE, COLONNE, ancre, puce):
        journal.warning("politique : repère absent, la phrase des fichiers n'est pas posée")


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if texte:
        puce = selon_forme_servie(texte, FICHIER_NON_RATTACHE)
        remplacer_passage(conn, TABLE, CLE, COLONNE, puce, "")

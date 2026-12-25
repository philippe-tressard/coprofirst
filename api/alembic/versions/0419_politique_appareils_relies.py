"""La politique dit l'accès donné à une montre ou à une télévision (#4073).

La puce se pose après « Données techniques », et les deux passages sur l'accès du téléphone à
la dernière alerte (0412) disent ce que le site en garde et ce qui l'efface. Sous l'ancre
exacte — un texte que l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même
clé (#1757).

Revision ID: 0419
Revises: 0418
"""

from alembic import op

from app.seed.contenus_legaux_appareils import APPAREILS_RELIES
from app.seed.contenus_legaux_notifications import ACCES_ALERTE_PRECISE
from app.seed.contenus_legaux_passkeys import DONNEES_TECHNIQUES
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0419"
down_revision = "0418"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


#: (passage d'avant, passage servi), sous la forme du gabarit.
PASSAGES = ((DONNEES_TECHNIQUES, DONNEES_TECHNIQUES + APPAREILS_RELIES), *ACCES_ALERTE_PRECISE)


def _forme(texte: str, passage: str) -> str:
    """Le passage sous la forme du texte servi, puce par puce."""
    puces = [f"{p}</li>" for p in passage.split("</li>") if p] if "</li>" in passage else [passage]
    return "".join(selon_forme_servie(texte, p) for p in puces)


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for avant, servi in PASSAGES:
        avant, servi = _forme(texte, avant), _forme(texte, servi)
        if servi not in texte:  # rejouée, elle n'écrit rien de plus
            remplacer_passage(conn, TABLE, CLE, COLONNE, avant, servi)


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    for avant, servi in PASSAGES:
        remplacer_passage(conn, TABLE, CLE, COLONNE, _forme(texte, servi), _forme(texte, avant))

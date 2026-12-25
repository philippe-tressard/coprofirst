"""La politique dit l'accès donné à une montre ou à une télévision (#4073).

La puce se pose après « Données techniques », sous l'ancre exacte — un texte que
l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit la même
clé (#1757).

Revision ID: 0417
Revises: 0416
"""

from alembic import op

from app.seed.contenus_legaux_appareils import APPAREILS_RELIES
from app.seed.contenus_legaux_passkeys import DONNEES_TECHNIQUES
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0417"
down_revision = "0416"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _formes(conn) -> tuple[str, str] | None:
    """L'ancre et la puce, sous la forme du texte servi. Rien en base : le gabarit est
    servi, et il porte déjà la rédaction."""
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return None
    return selon_forme_servie(texte, DONNEES_TECHNIQUES), selon_forme_servie(
        texte, APPAREILS_RELIES
    )


def upgrade() -> None:
    conn = op.get_bind()
    if formes := _formes(conn):
        ancre, puce = formes
        inserer_apres(conn, TABLE, CLE, COLONNE, ancre, puce)


def downgrade() -> None:
    conn = op.get_bind()
    if formes := _formes(conn):
        ancre, puce = formes
        remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + puce, ancre)

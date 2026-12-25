"""La politique dit que le téléphone lit lui-même le détail d'une alerte (#4053).

L'app lit le titre et les premières lignes d'une alerte ⚡ sur ce site, par un accès propre
au téléphone (table `jeton_avertissement`, 0411) : une phrase le dit dans la puce des
notifications sur téléphone, une autre en dit la durée. Insertion sous l'ancre exacte — un
texte que l'administrateur a réécrit ne change pas. Données seules : l'image précédente lit
la même clé (#1757).

Revision ID: 0412
Revises: 0411
"""

from alembic import op

from app.seed.contenus_legaux_notifications import (
    ANCRE_CONSERVATION_ACCES,
    ANCRE_LECTURE_ALERTE,
    CONSERVATION_ACCES_ALERTE,
    LECTURE_ALERTE,
)
from app.utils.textes_livres import (
    inserer_apres,
    lire_texte,
    remplacer_passage,
    selon_forme_servie,
)

revision = "0412"
down_revision = "0411"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}
PASSAGES = (
    (ANCRE_LECTURE_ALERTE, LECTURE_ALERTE),
    (ANCRE_CONSERVATION_ACCES, CONSERVATION_ACCES_ALERTE),
)


def _formes(conn) -> list[tuple[str, str]]:
    """Chaque ancre et son ajout, sous la forme du texte servi. Rien en base : le gabarit est
    servi, et il porte déjà la rédaction."""
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return []
    return [(selon_forme_servie(texte, a), selon_forme_servie(texte, p)) for a, p in PASSAGES]


def upgrade() -> None:
    conn = op.get_bind()
    for ancre, ajout in _formes(conn):
        inserer_apres(conn, TABLE, CLE, COLONNE, ancre, ajout)


def downgrade() -> None:
    conn = op.get_bind()
    for ancre, ajout in _formes(conn):
        remplacer_passage(conn, TABLE, CLE, COLONNE, ancre + ajout, ancre)

"""La politique dit que le message de bienvenue au groupe vaut pour tout arrivant (#4342).

Elle ne le disait que d'un nouveau locataire, et ne disait pas qu'on peut s'y opposer. Sous
l'ancre exacte — un texte que l'administrateur a réécrit ne change pas. Donnée seule :
l'image précédente lit la même clé (#1757).

Revision ID: 0446
Revises: 0445
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import BIENVENUE_AU_GROUPE
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0446"
down_revision = "0445"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _appliquer(avant: str, apres: str) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    remplacer_passage(
        conn,
        TABLE,
        CLE,
        COLONNE,
        selon_forme_servie(texte, avant),
        selon_forme_servie(texte, apres),
    )


def upgrade() -> None:
    _appliquer(*BIENVENUE_AU_GROUPE)


def downgrade() -> None:
    _appliquer(*reversed(BIENVENUE_AU_GROUPE))

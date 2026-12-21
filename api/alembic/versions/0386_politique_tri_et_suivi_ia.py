"""La politique servie dit deux transmissions à un modèle de langage qu'elle taisait (#3563).

Relevées le 21/12/2026 en rédigeant le registre des traitements :

- #3799 : le robot de tri de l'éditeur fait lire chaque signalement, réponses comprises,
  par un modèle d'Anthropic (`seed/contenus_legaux_signalements.TRI_PAR_L_EDITEUR`) ;
- #3801 : « Résumé des dossiers en cours » et « Fusion de dossiers » transmettent des
  dossiers à l'assistant (`seed/contenus_legaux_suivi_affaires.RESUME_ET_FUSION`).

Deux phrases neuves, chacune après son voisinage exact, sous la forme du texte servi —
le gabarit, ou celle de l'éditeur d'Admin › Pages légales (`&nbsp;`) — : un texte réécrit
ne change pas, une seconde passe n'écrit rien. Données seules : l'image précédente lit
les mêmes clés.

Revision ID: 0385
Revises: 0384
"""

from alembic import op

from app.seed.contenus_legaux_etat_descriptif import LECTURE_ETAT_DESCRIPTIF
from app.seed.contenus_legaux_signalements import ANCRE_TRI, TRI_PAR_L_EDITEUR
from app.seed.contenus_legaux_suivi_affaires import RESUME_ET_FUSION
from app.utils.textes_livres import inserer_apres, lire_texte, remplacer_passage

revision = "0385"
down_revision = "0384"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

#: La fin de la phrase de l'état descriptif, après laquelle vient celle du Suivi.
ANCRE_SUIVI = LECTURE_ETAT_DESCRIPTIF[LECTURE_ETAT_DESCRIPTIF.index("qu'une ") :]

#: (ancre, ajout) : une phrase neuve après son voisinage.
INSERTIONS = (
    (ANCRE_TRI, TRI_PAR_L_EDITEUR),
    (ANCRE_SUIVI, RESUME_ET_FUSION),
)


def _selon(texte_servi: str, passage: str) -> str:
    """Le passage sous la forme du texte servi : `&nbsp;` s'il porte la marque de l'éditeur."""
    return passage.replace("\xa0", "&nbsp;") if "&nbsp;" in texte_servi else passage


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for ancre, ajout in INSERTIONS:
        inserer_apres(conn, TABLE, CLE, COLONNE, _selon(texte, ancre), _selon(texte, ajout))


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    for ancre, ajout in INSERTIONS:
        a = _selon(texte, ancre)
        remplacer_passage(conn, TABLE, CLE, COLONNE, a + _selon(texte, ajout), a)

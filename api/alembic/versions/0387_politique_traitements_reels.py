"""La politique servie dit les traitements réels relevés par le registre (#3563).

Trois écarts entre le code et la politique de confidentialité, relevés le 21/12/2026 (les
deux autres, #3799 et #3801, sont portés par la 0386) :

- #3802 : la rotation des sauvegardes (`seed/contenus_legaux_sauvegardes.SAUVEGARDES`), et la
  fin de la garde hors ligne des pièces retirées (`seed/contenus_legaux_conservation.HORS_LIGNE`,
  une puce après l'entrée des dossiers, servie seulement là où la conservation est cochée —
  l'entrée garde sa rédaction, que l'image précédente reconnaît encore) ;
- #3804 : les intervenants extérieurs d'un point du conseil
  (`seed/contenus_legaux_destinataires.SYNDIC_PRESTATAIRES_ET_INTERVENANTS`) ;
- #3806 : la phrase de l'instance de référence qui disait Cloudflare acheminer « des flux
  chiffrés » (`CLOUDFLARE_*` ci-dessous : écrite à la main dans Admin › Pages légales, elle
  n'a pas de gabarit ; ailleurs, rien ne change). La consigne neuve du gabarit
  (`seed/contenus_legaux_identite.RELAIS_TLS`) n'est pas portée : elle s'adresse à
  l'administrateur qui renseigne ce paragraphe, que le constat de relecture lui signale
  déjà (« À RENSEIGNER ») — et le point 0h du pré-check refuse un passage sans prise.

Chaque passage change par un remplacement exact, sous les deux formes du texte servi — le
gabarit et celle de l'éditeur (`&nbsp;`, `<li><p>`) — : un texte réécrit ne change pas.
Rejouée, elle n'écrit rien de plus. Données seules : l'image précédente lit les mêmes clés.

Revision ID: 0387
Revises: 0386
"""

from alembic import op

from app.seed.contenus_legaux_conservation import ANCRE_GARDE, HORS_LIGNE
from app.seed.contenus_legaux_destinataires import (
    SYNDIC_ET_PRESTATAIRES,
    SYNDIC_PRESTATAIRES_ET_INTERVENANTS,
)
from app.seed.contenus_legaux_sauvegardes import SAUVEGARDES, SAUVEGARDES_ANCIEN
from app.utils.textes_livres import forme_editeur, inserer_apres, lire_texte, remplacer_passage

revision = "0387"
down_revision = "0386"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

#: La phrase de l'instance de référence (#3806), telle qu'elle est servie le 21/12/2026.
CLOUDFLARE_ANCIEN = (
    "achemine des flux chiffrés, sans accéder au contenu de la base ni aux documents"
)
CLOUDFLARE_NOUVEAU = (
    "termine le chiffrement des connexions. Elle les déchiffre à sa bordure avant de les "
    "relayer au serveur, et voit donc passer le contenu des échanges — pages consultées, "
    "documents envoyés ou téléchargés, cookies de connexion —, sans l'héberger. Elle "
    "n'accède pas à la base, et traite ce trafic selon ses propres conditions"
)

#: (ancre, ajout) : une puce neuve après son voisinage — l'entrée des dossiers n'est servie
#: que là où la conservation est cochée ; ailleurs, rien ne change.
INSERTIONS = ((ANCRE_GARDE, HORS_LIGNE),)
#: (avant, après) : un passage réécrit.
REMPLACEMENTS = (
    (SAUVEGARDES_ANCIEN, SAUVEGARDES),
    (SYNDIC_ET_PRESTATAIRES, SYNDIC_PRESTATAIRES_ET_INTERVENANTS),
    (CLOUDFLARE_ANCIEN, CLOUDFLARE_NOUVEAU),
)


def _selon(texte_servi: str, passage: str) -> str:
    """Le passage sous la forme du texte servi : celle de l'éditeur s'il y en a la marque."""
    if "&nbsp;" not in texte_servi:
        return passage
    if passage.startswith("<li>"):
        return forme_editeur(passage)
    if passage.endswith("</li>"):  # la fin d'une puce : son paragraphe se ferme d'abord
        passage = passage.removesuffix("</li>") + "</p></li>"
    return passage.replace("\xa0", "&nbsp;")


def upgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    for ancre, ajout in INSERTIONS:
        inserer_apres(conn, TABLE, CLE, COLONNE, _selon(texte, ancre), _selon(texte, ajout))
    for avant, apres in REMPLACEMENTS:
        remplacer_passage(conn, TABLE, CLE, COLONNE, _selon(texte, avant), _selon(texte, apres))


def downgrade() -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return
    for ancre, ajout in INSERTIONS:
        a, b = _selon(texte, ancre), _selon(texte, ajout)
        remplacer_passage(conn, TABLE, CLE, COLONNE, a + b, a)
    for avant, apres in REMPLACEMENTS:
        remplacer_passage(conn, TABLE, CLE, COLONNE, _selon(texte, apres), _selon(texte, avant))

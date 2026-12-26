"""La politique dit la base légale de chaque traitement et ce que l'assistant reçoit (#3303).

Chaque passage est remplacé s'il est resté identique ; un texte que l'administrateur a réécrit
ne change pas. Deux ajouts vont avec leur ancre exacte : le droit d'opposition, à la fin du
point 6, et la quatrième transmission automatique, qui ne s'ajoute que si le compte « Trois »
est encore là — sinon la phrase annoncerait trois et en citerait quatre. « Télémétrie d'usage »
n'existe que chez 5hostachy.fr. Données seules : l'image précédente lit la même clé (#1757).

Revision ID: 0425
Revises: 0424
"""

from alembic import op

from app.seed.contenus_legaux_assistant import (
    DEUXIEME,
    NOM_JAMAIS_TRANSMIS,
    PAR_LEUR_ROLE,
    PAR_LEUR_ROLE_TEXTES_TELS_QUELS,
    PV_AUTOMATIQUE,
    QUATRE_AUTOMATIQUES,
    QUESTION_TELLE_QUELLE,
    SECONDE,
    TEXTE_TEL_QUEL,
    TEXTES_TELS_QUELS_SAUF_ENTETE,
    TROIS_AUTOMATIQUES,
)
from app.seed.contenus_legaux_avis import APRES_EMAILS_TRANSACTIONNELS
from app.seed.contenus_legaux_bases import (
    BASES_LEGALES,
    COLLECTE,
    COLLECTE_ANCIEN,
    COURRIELS,
    FIN_DES_DROITS,
    INTERET_MESURE,
    INTERET_MESURE_ANCIEN,
    LISTE_DES_DROITS,
    LISTE_DES_DROITS_ANCIEN,
    OPPOSITION,
    SON_NOM_PEUT_RESTER,
    TELEMETRIE_USAGE,
    TELEMETRIE_USAGE_ANCIEN,
    TEXTES_NON_REECRITS,
)
from app.seed.contenus_legaux_signalements import CAPTURES_BUG
from app.utils.textes_livres import lire_texte, remplacer_passage, selon_forme_servie

revision = "0425"
down_revision = "0424"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}

#: (avant, après) — chacun pour lui-même.
PASSAGES = (
    *BASES_LEGALES,
    (APRES_EMAILS_TRANSACTIONNELS, COURRIELS),
    (TELEMETRIE_USAGE_ANCIEN, TELEMETRIE_USAGE),
    (COLLECTE_ANCIEN, COLLECTE),
    (INTERET_MESURE_ANCIEN, INTERET_MESURE),
    (NOM_JAMAIS_TRANSMIS, QUESTION_TELLE_QUELLE),
    (PAR_LEUR_ROLE, PAR_LEUR_ROLE_TEXTES_TELS_QUELS),
    (TEXTE_TEL_QUEL, TEXTES_TELS_QUELS_SAUF_ENTETE),
    (TEXTES_NON_REECRITS, SON_NOM_PEUT_RESTER),
    (LISTE_DES_DROITS_ANCIEN, LISTE_DES_DROITS),
    (FIN_DES_DROITS, FIN_DES_DROITS + OPPOSITION),
)
#: (avant, après) — tous ensemble, ou aucun.
QUATRIEME = (
    (TROIS_AUTOMATIQUES, QUATRE_AUTOMATIQUES),
    (SECONDE, DEUXIEME),
    (CAPTURES_BUG, CAPTURES_BUG + PV_AUTOMATIQUE),
)


def _poser(conn, paires) -> None:
    """Remplace chaque passage servi, sauf si le nouveau y est déjà (rejeu)."""
    for avant, apres in paires:
        servi = lire_texte(conn, TABLE, CLE, COLONNE) or ""
        avant, apres = (selon_forme_servie(servi, p) for p in (avant, apres))
        if apres not in servi or apres in avant:
            remplacer_passage(conn, TABLE, CLE, COLONNE, avant, apres)


def _jouer(conn, paires, ensemble) -> None:
    _poser(conn, paires)
    servi = lire_texte(conn, TABLE, CLE, COLONNE) or ""
    if all(selon_forme_servie(servi, avant) in servi for avant, _ in ensemble):
        _poser(conn, ensemble)


def upgrade() -> None:
    _jouer(op.get_bind(), PASSAGES, QUATRIEME)


def downgrade() -> None:
    defaire = [tuple(reversed(p)) for p in PASSAGES]
    _jouer(op.get_bind(), defaire, [tuple(reversed(p)) for p in QUATRIEME])

"""La politique dit que le conseil saisit le locataire arrivant, et ce que devient un bail sans bailleur.

#3778 : le conseil syndical enregistre le locataire qui vient d'emménager, avec ou sans
compte, sur le lot d'un copropriétaire inscrit ou non. Deux puces du texte SERVI changent,
chacune par un remplacement exact (`seed/contenus_legaux_destinataires`) : un texte qui ne
porte plus la phrase d'avant (réécrit par l'administrateur) ne change pas.

- « 2. Données collectées » : le conseil, comme le bailleur, enregistre l'identité d'un
  locataire sans compte ; son inscription l'efface au profit de son compte.
- « 5. Durée de conservation » : un bail sans bailleur inscrit est conservé jusqu'à ce que
  le copropriétaire le reprenne, ou que le conseil le supprime.

Deux formes de texte servi, comme la 0349 : celle du gabarit, et celle de l'éditeur
d'Admin › Pages légales (`&nbsp;`, puces en `<li><p>…</p></li>`). Données seules :
l'image précédente lit les mêmes clés (#1757).

Revision ID: 0377
Revises: 0376
"""

from alembic import op

from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_BAUX,
    CONSERVATION_BAUX_ARRIVANT,
    PERSONNES_SANS_COMPTE,
    PERSONNES_SANS_COMPTE_ARRIVANT,
)
from app.utils.textes_livres import forme_editeur, lire_texte, remplacer_passage

revision = "0377"
down_revision = "0376"
branch_labels = None
depends_on = None

TABLE, COLONNE = "config_site", "valeur"  # identifiants : constantes du fichier
CLE = {"cle": "politique_confidentialite"}


def _puce(puce: str, editeur: bool) -> str:
    return forme_editeur(puce) if editeur else puce


def _appliquer(sens: int) -> None:
    conn = op.get_bind()
    texte = lire_texte(conn, TABLE, CLE, COLONNE)
    if not texte:
        return  # rien en base : le gabarit est servi, et il porte déjà la rédaction
    editeur = "&nbsp;" in texte
    for avant, apres in (
        (PERSONNES_SANS_COMPTE, PERSONNES_SANS_COMPTE_ARRIVANT),
        (CONSERVATION_BAUX, CONSERVATION_BAUX_ARRIVANT),
    ):
        avant, apres = _puce(avant, editeur), _puce(apres, editeur)
        if sens < 0:
            avant, apres = apres, avant
        remplacer_passage(conn, TABLE, CLE, COLONNE, avant, apres)


def upgrade() -> None:
    _appliquer(+1)


def downgrade() -> None:
    _appliquer(-1)

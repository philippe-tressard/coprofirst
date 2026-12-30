"""La FAQ cite les prix des badges au lieu de les recopier (#4370).

La réponse à « Quel prix pour ces badges ? » portait les deux montants, seule source du tarif.
Ils entrent dans les réglages (`acces_prix_*`) et la réponse les cite (`{prix_vigik}`). Aucun
montant n'est écrit ici : chaque copropriété a le sien. Au moindre doute (`prix_faq.relever`),
ni la réponse ni les réglages ne changent, et les prix se saisissent dans l'administration.

Revenir à l'image précédente montrerait le repère au lieu du prix, dans cette seule réponse.

Revision ID: 0456
Revises: 0455
"""

import logging
import re

import sqlalchemy as sa
from alembic import op

from app.utils.demandes_acces.prix_faq import afficher, cite_un_prix, relever
from app.utils.demandes_acces.reglages import cle_prix

revision = "0456"
down_revision = "0455"
branch_labels = None
depends_on = None

#: La question que deux écrans visent par `/faq#badge-prix` (`#lib/faq`, `estQuestionPrixBadge`).
QUESTION = re.compile(r"prix.*badge|badge.*prix", re.I)

journal = logging.getLogger("alembic.0456")

_faq = sa.table("faq_item", sa.column("id"), sa.column("question"), sa.column("reponse"))
_config = sa.table("config_site", sa.column("cle"), sa.column("valeur"))


def _prix_regles(conn) -> dict[str, int]:
    lignes = conn.execute(sa.select(_config).where(_config.c.cle.like("acces_prix_%"))).all()
    return {li.cle.removeprefix("acces_prix_"): int(li.valeur) for li in lignes if li.valeur}


def _ecrire(conn, ident: int, reponse: str) -> None:
    conn.execute(sa.update(_faq).where(_faq.c.id == ident).values(reponse=reponse))


def upgrade() -> None:
    conn = op.get_bind()
    lues = {
        q.id: lu
        for q in conn.execute(sa.select(_faq)).all()
        if QUESTION.search(q.question) and (lu := relever(q.reponse))
    }
    if len(lues) != 1 or _prix_regles(conn):
        journal.info("prix des badges : %s réponse(s) les porte(nt), rien à reprendre", len(lues))
        return
    ((ident, (reponse, prix)),) = lues.items()
    _ecrire(conn, ident, reponse)
    regles = [{"cle": cle_prix(cle), "valeur": str(centimes)} for cle, centimes in prix.items()]
    conn.execute(sa.insert(_config), regles)


def downgrade() -> None:
    conn = op.get_bind()
    prix = _prix_regles(conn)
    for q in conn.execute(sa.select(_faq)).all():
        if cite_un_prix(q.reponse):
            _ecrire(conn, q.id, afficher(q.reponse, prix))
    conn.execute(sa.delete(_config).where(_config.c.cle.like("acces_prix_%")))

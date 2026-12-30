"""Un lien par compte et par lot, un vote par personne : la base le tient (#4368)

Seul le code le vérifiait, avant d'écrire ; deux envois simultanés passaient. Les votes d'un
compte supprimé n'ont plus d'auteur (`user_id` vide) : ils coexistent.

Une base qui porte déjà des doublons garde ses lignes et ne reçoit pas la contrainte : rien ne
dit lequel retirer, et une migration qui échoue arrêterait le site (`start.sh`). Le journal le dit.

L'image précédente vérifie avant d'écrire : elle vit avec ces contraintes (#1757).

Revision ID: 0450
Revises: 0449
"""

import logging

from alembic import op

from app.utils.colonnes_presentes import nb_doublons, unicites_presentes

revision = "0450"
down_revision = "0449"
branch_labels = None
depends_on = None

#: (table, nom, colonnes) — identifiants : constantes du fichier.
UNICITES = (
    ("user_lot", "uq_user_lot", ("user_id", "lot_id")),
    ("vote_sondage", "uq_vote_sondage", ("sondage_id", "user_id")),
    ("vote_idee", "uq_vote_idee", ("idee_id", "user_id")),
)

journal = logging.getLogger("alembic.0450")


def upgrade() -> None:
    conn = op.get_bind()
    for table, nom, colonnes in UNICITES:
        if nom in unicites_presentes(conn, table):
            continue
        doublons = nb_doublons(conn, table, colonnes)
        if doublons:
            journal.warning("%s : %s doublon(s), %s n'est pas posée", table, doublons, nom)
            continue
        op.create_unique_constraint(nom, table, list(colonnes))
        journal.info("%s : %s posée", table, nom)


def downgrade() -> None:
    conn = op.get_bind()
    for table, nom, _ in UNICITES:
        if nom in unicites_presentes(conn, table):
            op.drop_constraint(nom, table, type_="unique")

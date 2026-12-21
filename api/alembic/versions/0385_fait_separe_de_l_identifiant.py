"""Le fait quitte l'identifiant du compte, que la suppression du compte délie (#3805).

Trois colonnes disaient un FAIT par la seule présence d'un identifiant de compte, sans
clé étrangère : la suppression de ce compte ne pouvait pas les délier sans changer
ce qu'elles disaient.

- `point_conseil_present.valide_par_id` : renseigné, le présent a validé par dérogation ;
  vide, il a validé lui-même par son lien.
- `point_conseil_commentaire.saisi_par_id` : renseigné, c'est l'accord saisi pour le
  présent ; vide, c'est une OBJECTION, qui suspend la validation d'office.
- `point_conseil.valide_par_id` : renseigné, le compte rendu a été validé en l'état ;
  vide, il a été validé d'office.

Chaque fait prend sa colonne (`par_derogation`, `valide_en_l_etat`), reprise ici depuis
l'identifiant. Et `versement_courriel.transfere_par_id` devient facultatif : la
suppression du compte le délie.

Ajout seul, compatible avec la version précédente du code : elle ignore les nouvelles
colonnes, qui ont une valeur par défaut, et écrit toujours `transfere_par_id`. Aucune
donnée n'est effacée. Les identifiants orphelins déjà en base (comptes supprimés avant
ce lot) sont traités dans un second temps, qui passera seul.

Revision ID: 0385
Revises: 0384
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0385"
down_revision = "0384"
branch_labels = None
depends_on = None

#: (table, colonne du fait, reprise du fait depuis l'identifiant qui le portait).
FAITS = (
    (
        "point_conseil_present",
        "par_derogation",
        "UPDATE point_conseil_present SET par_derogation = TRUE WHERE valide_par_id IS NOT NULL",
    ),
    (
        "point_conseil_commentaire",
        "par_derogation",
        "UPDATE point_conseil_commentaire SET par_derogation = TRUE WHERE saisi_par_id IS NOT NULL",
    ),
    (
        "point_conseil",
        "valide_en_l_etat",
        "UPDATE point_conseil SET valide_en_l_etat = TRUE WHERE valide_par_id IS NOT NULL",
    ),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table, fait, reprise in FAITS:
        if fait not in colonnes_presentes(bind, table):
            op.add_column(
                table,
                sa.Column(fait, sa.Boolean(), nullable=False, server_default=sa.false()),
            )
        op.execute(reprise)
    op.alter_column("versement_courriel", "transfere_par_id", nullable=True)


def downgrade() -> None:
    """Retire les colonnes du fait. `transfere_par_id` reste facultatif : un versement
    délié n'a plus d'auteur à rendre, et la version précédente le lit déjà sans lui."""
    for table, fait, _ in FAITS:
        op.drop_column(table, fait)

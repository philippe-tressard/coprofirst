"""La demande de badge nomme le lot comme partout : « Place 50 (lot 490) » (#3975)

Le courriel au conseil disait « Lot 490 ». Un modèle reformulé depuis l'administration n'est
pas touché (`remplacer_passage`), et `lot.numero` lui reste servi. Données seules : l'image
précédente ne sert pas `lot.nom`, le modèle y rend alors le numéro (#1757).

Revision ID: 0405
Revises: 0404
"""

from alembic import op

from app.utils.textes_livres import remplacer_passage

revision = "0405"
down_revision = "0404"
branch_labels = None
depends_on = None

#: (code, avant, après) — relu par `test_les_migrations_disent_la_meme_chose_que_le_seed`.
REMPLACEMENTS_CORPS: list[tuple[str, str, str]] = [
    ("vigik_commande_recue", "· Lot {{ lot.numero }}", "· {{ lot.nom or lot.numero }}"),
]


def upgrade() -> None:
    conn = op.get_bind()
    for code, ancien, nouveau in REMPLACEMENTS_CORPS:
        remplacer_passage(conn, "modele_email", {"code": code}, "corps_html", ancien, nouveau)


def downgrade() -> None:
    conn = op.get_bind()
    for code, ancien, nouveau in REMPLACEMENTS_CORPS:
        remplacer_passage(conn, "modele_email", {"code": code}, "corps_html", nouveau, ancien)

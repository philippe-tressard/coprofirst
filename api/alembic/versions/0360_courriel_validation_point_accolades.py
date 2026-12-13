"""Le courriel de validation d'un point CS / Syndic n'affiche plus « }} » après chaque titre (#3324)

Le seed de `point_conseil_validation` écrivait, depuis #2082, `{{ a.marque | default() }}}}` :
une f-string coupée en deux laissait deux accolades hors balise, rendues telles quelles
après chaque titre d'affaire. La 0303 avait posé la bonne forme sur les bases existantes
(`default('')`) ; une base SEMÉE depuis le seed fautif (installation neuve, démonstration)
ou un modèle remis par défaut depuis l'écran porte la mauvaise. Celle-ci y pose la forme de
la 0303, désormais celle du seed. Une base où la 0303 a porté n'a pas le passage fautif :
rien ne change. Un passage reformulé depuis Admin › E-mails n'est pas touché
(`remplacer_passage`). Données seules ; l'image précédente lit les mêmes colonnes (#1757).

Revision ID: 0360
Revises: 0359
"""

from alembic import op

from app.utils.textes_livres import remplacer_passage

revision = "0360"
down_revision = "0359"
branch_labels = None
depends_on = None

#: (code, avant, après) — relu par `test_les_migrations_disent_la_meme_chose_que_le_seed`.
REMPLACEMENTS_CORPS: list[tuple[str, str, str]] = [
    (
        "point_conseil_validation",
        "{{ a.marque | default() }}}}</p>",
        "{{ a.marque | default('') }}</p>",
    ),
]


def upgrade() -> None:
    conn = op.get_bind()
    for code, ancien, nouveau in REMPLACEMENTS_CORPS:
        remplacer_passage(conn, "modele_email", {"code": code}, "corps_html", ancien, nouveau)


def downgrade() -> None:
    #  Rien à défaire : remettre la forme fautive abîmerait aussi les lignes que la 0303
    #  avait posées justes (la production) — la migration ne sait plus lesquelles elle a
    #  corrigées. Revenir en arrière est un changement d'image (#1757).
    pass

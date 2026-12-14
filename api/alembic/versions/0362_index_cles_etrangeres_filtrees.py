"""Les clés étrangères les plus filtrées reçoivent un index (#3430).

PostgreSQL n'indexe pas une clé étrangère de lui-même, et les modèles n'en
déclaraient que 24 sur 147. Ces dix colonnes sont lues à chaque écran : le fil
d'une affaire (`ticket_evolution`, `message_ticket`, `document`), les lots d'un
compte (`user_lot`), la cloche (`notification`), les votes (`vote_sondage`,
`vote_idee`), le bail d'un locataire, les jetons de session. Le modèle porte
`index=True` dans le même lot : une base NEUVE les reçoit par le schéma initial
(`utils/schema_initial`), marquée à la tête, sans jouer cette migration.

Un index ajouté est compatible avec la version précédente du code (#1757).
`CREATE INDEX` ordinaire, dans la transaction de la migration : il bloque les
écritures de la table le temps de sa construction. La taille des tables en
production n'a pas été lue (INCONNU au lot) ; celles d'une copropriété se
comptent en milliers de lignes. `CONCURRENTLY` sortirait de la transaction et,
interrompu, laisserait un index invalide que `if_not_exists` sauterait ensuite.

Rejouable : `if_not_exists` — un redémarrage après une migration interrompue la
relance (0312). Les noms sont ceux que SQLModel donne (`ix_<table>_<colonne>`).

Revision ID: 0362
Revises: 0361
"""

from alembic import op

revision = "0362"
down_revision = "0361"
branch_labels = None
depends_on = None

#: (table, colonne) — identifiants : constantes du fichier.
INDEX = (
    ("ticket_evolution", "ticket_id"),
    ("message_ticket", "ticket_id"),
    ("document", "ticket_id"),
    ("user_lot", "user_id"),
    ("user_lot", "lot_id"),
    ("notification", "destinataire_id"),
    ("vote_sondage", "sondage_id"),
    ("vote_idee", "idee_id"),
    ("location_bail", "locataire_id"),
    ("refresh_token", "user_id"),
)


def upgrade() -> None:
    for table, colonne in INDEX:
        op.create_index(f"ix_{table}_{colonne}", table, [colonne], if_not_exists=True)


def downgrade() -> None:
    for table, colonne in INDEX:
        op.drop_index(f"ix_{table}_{colonne}", table_name=table, if_exists=True)

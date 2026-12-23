"""La migration 0396 retire les synthèses IA déjà produites pour un bug (#3848).

Test de transition : il se retire après la MEP qui applique la 0396
(`test_migrations_livrees_sans_test.py` le rappelle au train suivant).
"""

from __future__ import annotations

from sqlalchemy import text

from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

#: Les tables telles que la 0396 les trouve : seulement les colonnes qu'elle lit.
#: Affaires : 1 bug (synthèse validée), 2 bug (demande en file), 3 bug (déjà
#: annulée), 4 panne (synthèse validée), 5 bug dont la Suite est citée par un message.
AVANT = (
    "CREATE TABLE ticket (id SERIAL PRIMARY KEY, categorie TEXT)",
    "CREATE TABLE ticket_evolution (id SERIAL PRIMARY KEY, ticket_id INTEGER, type TEXT)",
    "CREATE TABLE message_ticket (id SERIAL PRIMARY KEY,"
    " evolution_id INTEGER REFERENCES ticket_evolution(id))",
    "CREATE TABLE synthese_affaire (id SERIAL PRIMARY KEY, ticket_id INTEGER,"
    " evolution_id INTEGER, statut TEXT, synthese TEXT, mis_a_jour_le TIMESTAMP)",
    "INSERT INTO ticket (id, categorie) VALUES"
    " (1, 'bug'), (2, 'bug'), (3, 'bug'), (4, 'panne'), (5, 'bug')",
    "INSERT INTO ticket_evolution (id, ticket_id, type) VALUES"
    " (10, 1, 'synthese'), (11, 1, 'commentaire'), (30, 3, 'synthese'),"
    " (40, 4, 'synthese'), (50, 5, 'synthese')",
    "INSERT INTO message_ticket (id, evolution_id) VALUES (1, 50)",
    "INSERT INTO synthese_affaire (id, ticket_id, evolution_id, statut, synthese) VALUES"
    " (1, 1, 10, 'validee', 'texte du bug'), (2, 2, NULL, 'a_produire', NULL),"
    " (3, 3, 30, 'annulee', 'ancienne'), (4, 4, 40, 'validee', 'texte de la panne'),"
    " (5, 5, 50, 'brouillon', 'cité')",
)


def _syntheses(conn) -> dict[int, tuple]:
    lignes = conn.execute(
        text("SELECT id, statut, evolution_id, synthese FROM synthese_affaire ORDER BY id")
    ).all()
    return {i: (statut, evol, texte) for i, statut, evol, texte in lignes}


def _suites(conn) -> set[int]:
    return set(conn.execute(text("SELECT id FROM ticket_evolution")).scalars())


def test_les_syntheses_des_bugs_sont_retirees_et_les_autres_restent():
    moteur = moteur_de_test(schema=False)
    with moteur.begin() as conn:
        for sql in AVANT:
            conn.execute(text(sql))
    migration = charger_migration("0396")

    jouer_pas(moteur, migration.upgrade)
    jouer_pas(moteur, migration.upgrade)  # rejouée : plus rien de vivant à retirer

    with moteur.connect() as conn:
        assert _syntheses(conn) == {
            #  Retirée comme par « Retirer la synthèse » : annulée, Suite partie, texte gardé.
            1: ("annulee", None, "texte du bug"),
            2: ("annulee", None, None),
            3: ("annulee", 30, "ancienne"),  # déjà annulée : intacte
            4: ("validee", 40, "texte de la panne"),  # une panne garde la sienne
            #  Suite citée par un message : gardée et rattachée, la synthèse annulée la masque.
            5: ("annulee", 50, "cité"),
        }
        #  Seule la Suite porteuse du bug part ; son commentaire et les autres restent.
        assert _suites(conn) == {11, 30, 40, 50}

    jouer_pas(moteur, migration.downgrade)

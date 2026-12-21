"""Les synthèses IA déjà produites pour un bug sont retirées (#3848)

Depuis cette version, un bug clos ne reçoit plus de synthèse
(`synthese_affaire.production.peut_etre_produite`, arbitrage n° 95). Celles qu'il a
reçues avant sont retirées, sur la décision de l'utilisateur du 21/12/2026 (« les
retirer »).

Le geste est celui du conseil, « Retirer la synthèse » (`DELETE
/tickets/{id}/synthese`), appliqué à chaque bug : la Suite porteuse quitte le fil
(elle ne porte aucun texte, il vit dans `synthese_affaire`), et la synthèse passe
`annulee` — « gardée, plus affichée ». Son texte reste en base : rien n'est perdu
qu'un retour en arrière ne retrouve en relisant la ligne.

Une demande encore en file (`a_produire`) passe `annulee` de même : la file
l'annulerait à son passage, la migration le fait d'emblée.

Additive pour la version précédente (#1757) : elle lit `annulee` et un fil sans la
Suite, comme après le geste du conseil. Rejouée, elle ne touche plus rien (plus
aucune synthèse vivante de bug).

Revision ID: 0386
Revises: 0385
"""

from sqlalchemy import text

from alembic import op

revision = "0386"
down_revision = "0385"
branch_labels = None
depends_on = None

#: Les synthèses vivantes d'un bug — la même sélection pour les deux gestes. Une
#: constante de ce fichier, concaténée (jamais une valeur : celles-ci sont liées).
_VIVANTES_DE_BUGS = """
    SELECT s.id FROM synthese_affaire s
    JOIN ticket t ON t.id = s.ticket_id
    WHERE CAST(t.categorie AS TEXT) = :bug
      AND s.statut IN (:a_produire, :brouillon, :validee)
"""

#  La Suite porteuse d'abord : la synthèse annulée n'y pointera plus. Une Suite
#  qu'un message citerait (`message_ticket.evolution_id`, jamais une Suite
#  `synthese` en pratique) reste, plutôt que de casser la clé étrangère.
RETIRER_LES_SUITES = text(
    """
    DELETE FROM ticket_evolution e
    WHERE e.type = :type_synthese
      AND e.id IN (
        SELECT s.evolution_id FROM synthese_affaire s
        WHERE s.evolution_id IS NOT NULL AND s.id IN ("""
    + _VIVANTES_DE_BUGS
    + """)
      )
      AND NOT EXISTS (SELECT 1 FROM message_ticket m WHERE m.evolution_id = e.id)
    """
).bindparams(
    type_synthese="synthese",
    bug="bug",
    a_produire="a_produire",
    brouillon="brouillon",
    validee="validee",
)

#  `evolution_id` ne se vide que si la Suite est partie : une Suite gardée (citée par
#  un message) reste rattachée à sa synthèse, donc masquée comme toute annulée.
ANNULER_LES_SYNTHESES = text(
    """
    UPDATE synthese_affaire s
    SET statut = :annulee,
        evolution_id = CASE
          WHEN EXISTS (SELECT 1 FROM ticket_evolution e WHERE e.id = s.evolution_id)
          THEN s.evolution_id ELSE NULL END,
        mis_a_jour_le = CURRENT_TIMESTAMP AT TIME ZONE 'UTC'
    WHERE s.id IN ("""
    + _VIVANTES_DE_BUGS
    + """)
    """
).bindparams(
    annulee="annulee",
    bug="bug",
    a_produire="a_produire",
    brouillon="brouillon",
    validee="validee",
)


def upgrade():
    op.execute(RETIRER_LES_SUITES)
    op.execute(ANNULER_LES_SYNTHESES)


def downgrade():
    #  Rien à défaire : la version précédente lit une synthèse `annulee` et un fil
    #  sans sa Suite, comme après « Retirer la synthèse ».
    pass

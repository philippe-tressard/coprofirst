"""Rattrapage des durées arbitrées le 21/12/2026 (#3803) : relances, versements, délégations,
noms d'import, contact des présents.

Le code applique désormais ces règles : au geste (validation d'un versement,
révocation d'une délégation, validation d'un point du conseil), et chaque semaine (`utils/conservation_donnees.purger`,
lancée par `maintenance.purger`). Cette migration les applique UNE fois à la MEP, aux
lignes d'avant, sans attendre le dimanche :

- une relance de plus de 3 ans part, avec les réponses du syndic ;
- un versement validé, ou vieux de plus de 90 jours, perd le nom et l'adresse de son
  premier auteur ; la ligne reste ;
- une délégation finie (révoquée, expirée, ou dont la date de fin est passée) perd son
  motif, et part si elle est finie depuis plus d'un an ;
- une ligne de classeur importée depuis plus de 2 ans perd ses noms (la chaîne vide
  pour le nom du propriétaire, obligatoire) ; la ligne reste ;
- un présent à un point du conseil validé SANS PDF rangé perd son téléphone et son
  courriel. Un PDF rangé qui les imprime se refait d'abord : la purge s'en charge
  (`points_conseil_regeneration`, WeasyPrint hors d'une migration), puis efface.

Les règles sont recopiées ici en SQL, figées : une migration ne suit pas le code qui
évolue après elle. Idempotente : un second passage ne trouve plus rien. Compatible avec
la version précédente du code, qui lit ces champs comme facultatifs. Le retour arrière
ne rend pas ce qui est effacé : c'est le but.

Revision ID: 0387
Revises: 0386
"""

from datetime import timedelta

from alembic import op
from sqlalchemy import text

from app.utils import horloge

revision = "0387"
down_revision = "0386"
branch_labels = None
depends_on = None

#: Les délégations finies avant `:instant` (révocation) ou `:jour` (date de fin) : la
#: condition est écrite en littéral dans chaque requête, jamais interpolée (S608).


def upgrade() -> None:
    maintenant = horloge.maintenant()
    aujourd_hui = horloge.aujourd_hui()
    trois_ans = maintenant - timedelta(days=3 * 365)
    op.execute(
        text(
            "DELETE FROM reponse_relance WHERE relance_id IN "
            "(SELECT id FROM relance_courriel WHERE cree_le < :limite)"
        ).bindparams(limite=trois_ans)
    )
    op.execute(
        text("DELETE FROM relance_courriel WHERE cree_le < :limite").bindparams(limite=trois_ans)
    )
    op.execute(
        text(
            "UPDATE versement_courriel SET premier_nom = NULL, premier_adresse = NULL "
            "WHERE (valide_le IS NOT NULL OR cree_le < :limite) "
            "AND (premier_nom IS NOT NULL OR premier_adresse IS NOT NULL)"
        ).bindparams(limite=maintenant - timedelta(days=90))
    )
    op.execute(
        text(
            "UPDATE delegation SET motif = '' WHERE motif <> '' AND "
            "((CAST(statut AS TEXT) IN ('revoquee', 'expiree') AND revoque_le < :instant) "
            "OR date_fin < :jour)"
        ).bindparams(instant=maintenant, jour=aujourd_hui)
    )
    op.execute(
        text(
            "DELETE FROM delegation WHERE "
            "((CAST(statut AS TEXT) IN ('revoquee', 'expiree') AND revoque_le < :instant) "
            "OR date_fin < :jour)"
        ).bindparams(
            instant=maintenant - timedelta(days=365), jour=aujourd_hui - timedelta(days=365)
        )
    )


    deux_ans = maintenant - timedelta(days=2 * 365)
    for sql in (
        "UPDATE vigik_import SET nom_proprietaire = '', nom_locataire = NULL "
        "WHERE importe_le < :limite AND (nom_proprietaire <> '' OR nom_locataire IS NOT NULL)",
        "UPDATE telecommande_import SET nom_proprietaire = '', nom_locataire = NULL "
        "WHERE importe_le < :limite AND (nom_proprietaire <> '' OR nom_locataire IS NOT NULL)",
        "UPDATE lot_import SET nom_coproprietaire = NULL "
        "WHERE importe_le < :limite AND nom_coproprietaire IS NOT NULL",
    ):
        op.execute(text(sql).bindparams(limite=deux_ans))
    op.execute(
        "UPDATE point_conseil_present SET telephone = NULL, email = NULL "
        "WHERE (telephone IS NOT NULL OR email IS NOT NULL) "
        "AND point_id IN (SELECT id FROM point_conseil WHERE etat = 'valide' AND pdf_cle IS NULL)"
    )


def downgrade() -> None:
    """Rien à rendre : l'effacement est voulu."""

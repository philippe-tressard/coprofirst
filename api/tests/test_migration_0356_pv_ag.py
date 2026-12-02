"""La 0356 pose le profil des PV d'AG et y rattache `pv_ag` (#3255).

La base est celle de la production du 02/12/2026 : les profils d'avant le lot,
`pv_ag` sur `copropriétaires_et_cs`. Après la migration, `pv_ag` est sur
`PROFIL_PV_AG`, `contrat_fournisseur` n'a pas bougé, et le profil porte les rôles
du seed. Rejouée, elle n'écrit rien de plus ; défaite, `pv_ag` revient.

⚠️ Test de TRANSITION : il se supprime après la MEP qui applique la 0356
(décision du 30/09/2026). Les quatre rôles restent tenus par `test_pv_ag_lecteurs.py`.
"""

from __future__ import annotations

import json

import sqlalchemy as sa

from app.seed.profils_documents import PROFIL_PV_AG, PROFILS
from tests import aides_migrations
from tests.aides_base import moteur_de_test
from tests.aides_migrations import jouer_pas


def _profil_de(moteur, categorie: str) -> str:
    with moteur.connect() as conn:
        return conn.execute(
            sa.text(
                "SELECT p.code FROM categorie_document c "
                "JOIN profil_acces_document p ON p.id = c.profil_acces_id WHERE c.code = :c"
            ).bindparams(c=categorie)
        ).scalar_one()


def _poser_la_production(moteur) -> None:
    """Les profils d'avant le lot, `pv_ag` et `contrat_fournisseur` comme en production."""
    with moteur.begin() as conn:
        for p in PROFILS:
            if p["code"] == PROFIL_PV_AG:
                continue
            conn.execute(
                sa.text(
                    "INSERT INTO profil_acces_document "
                    "(code, libelle, description, roles_autorises, require_cs, actif) "
                    "VALUES (:code, :libelle, :description, :roles, :cs, TRUE)"
                ).bindparams(
                    code=p["code"],
                    libelle=p["libelle"],
                    description=p["description"],
                    roles=p["roles_autorises"],
                    cs=p["require_cs"],
                )
            )
        for code in ("pv_ag", "contrat_fournisseur"):
            conn.execute(
                sa.text(
                    "INSERT INTO categorie_document "
                    "(code, libelle, profil_acces_id, perimetre_defaut, surcharge_autorisee, actif) "
                    "VALUES (:code, :code, (SELECT id FROM profil_acces_document "
                    "WHERE code = 'copropriétaires_et_cs'), 'bâtiment', TRUE, TRUE)"
                ).bindparams(code=code)
            )


def test_la_migration_passe_pv_ag_sur_le_profil_neuf():
    moteur = moteur_de_test()
    _poser_la_production(moteur)
    assert _profil_de(moteur, "pv_ag") == "copropriétaires_et_cs", "cas zéro"

    migration = aides_migrations.charger_migration("0356")
    jouer_pas(moteur, migration.upgrade)
    assert _profil_de(moteur, "pv_ag") == PROFIL_PV_AG
    assert _profil_de(moteur, "contrat_fournisseur") == "copropriétaires_et_cs"
    with moteur.connect() as conn:
        roles = conn.execute(
            sa.text("SELECT roles_autorises FROM profil_acces_document WHERE code = :p").bindparams(
                p=PROFIL_PV_AG
            )
        ).scalar_one()
    assert sorted(json.loads(roles)) == ["propriétaire", "syndic"]

    jouer_pas(moteur, migration.upgrade)  # un redémarrage la rejoue : rien de plus
    with moteur.connect() as conn:
        assert (
            conn.execute(
                sa.text("SELECT count(*) FROM profil_acces_document WHERE code = :p").bindparams(
                    p=PROFIL_PV_AG
                )
            ).scalar_one()
            == 1
        )

    jouer_pas(moteur, migration.downgrade)
    assert _profil_de(moteur, "pv_ag") == "copropriétaires_et_cs"
    moteur.dispose()

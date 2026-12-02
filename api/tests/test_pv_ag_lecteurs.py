"""Qui lit un PV d'AG : les copropriétaires, le conseil et le syndic — pas les locataires (#3255).

Décision de Philippe du 02/12/2026 (option 3 de #3255). Elle reprend l'arbitrage du
29/08/2026 écrit dans `document_visible` : « une AG doit être visible par tous les
copropriétaires, syndic et CS ».

## Ce qui s'était passé
La production et le seed divergeaient. `_run_category_migrations` (retirée par #3254)
avait passé `pv_ag` sur `copropriétaires_et_cs` du temps de SQLite : ni le syndic ni
les locataires ne lisaient les PV. Le seed, lui, donnait `résidence_tous`, où les deux
lisaient. Aucune des deux valeurs ne disait la règle.

## Ce que ces tests fixent
- le profil de `pv_ag` dans le SEED, ce qu'une base neuve reçoit : les quatre
  rôles, dans les deux sens ;
- la migration 0356 sur une base à l'état de la production : le profil y est posé,
  `pv_ag` y passe, et rien d'autre ne bouge.
"""

from __future__ import annotations

import json

import sqlalchemy as sa

from app.models.roles import RoleUtilisateur, StatutUtilisateur
from app.seed.profils_documents import CATEGORIES, PROFIL_PV_AG, PROFILS
from app.utils.visibility import document_visible

from tests import aides_migrations
from tests.aides_base import moteur_de_test
from tests.aides_migrations import jouer_pas


class _Profil:
    def __init__(self, code: str):
        (profil,) = [p for p in PROFILS if p["code"] == code]
        self.code = code
        self.roles_autorises = profil["roles_autorises"]


class _Session:
    """`document_visible` ne lit que le profil de la catégorie (`session.get`)."""

    def __init__(self, profil: _Profil):
        self._profil = profil

    def get(self, _modele, _id):
        return self._profil


class _Lecteur:
    """Les champs que `document_visible` lit — rôles, statut, lots."""

    def __init__(self, statut: StatutUtilisateur, *roles: RoleUtilisateur):
        self.statut = statut
        self.roles = [r.value for r in roles]
        self.user_lots = []

    def has_role(self, *roles) -> bool:
        return any(getattr(r, "value", r) in self.roles for r in roles)


def _pv_ag_du_seed():
    """Un PV d'AG de toute la copropriété, rattaché à la catégorie telle que le seed la pose."""
    (ligne,) = [c for c in CATEGORIES if c[0] == "pv_ag"]
    code, _libelle, profil_code, _perimetre, _surcharge = ligne
    categorie = type("Categorie", (), {"code": code, "profil_acces_id": 1})()
    doc = type(
        "Document",
        (),
        {
            "categorie": categorie,
            "categorie_id": 1,
            "profil_acces_override_id": None,
            "contrat_id": None,
            "ticket_id": None,
            "evenement_id": None,
            "document_parent_id": None,
            "diagnostic_rapport_id": None,
            "regle_residence_id": None,
            "perimetre": "résidence",
            "batiment_id": None,
            "lot_id": None,
            "batiments_ids_json": None,
        },
    )()
    return doc, _Session(_Profil(profil_code))


LECTEURS = {
    "copropriétaire occupant": (
        _Lecteur(
            StatutUtilisateur.copropriétaire_résident,
            RoleUtilisateur.propriétaire,
            RoleUtilisateur.résident,
        ),
        True,
    ),
    "copropriétaire bailleur": (
        _Lecteur(StatutUtilisateur.copropriétaire_bailleur, RoleUtilisateur.propriétaire),
        True,
    ),
    "conseil syndical": (
        _Lecteur(
            StatutUtilisateur.copropriétaire_résident,
            RoleUtilisateur.propriétaire,
            RoleUtilisateur.conseil_syndical,
        ),
        True,
    ),
    "syndic": (_Lecteur(StatutUtilisateur.syndic, RoleUtilisateur.externe), True),
    "locataire": (_Lecteur(StatutUtilisateur.locataire, RoleUtilisateur.résident), False),
}


def test_les_lecteurs_d_un_pv_d_ag():
    doc, session = _pv_ag_du_seed()
    lu = {nom: document_visible(lecteur, doc, session) for nom, (lecteur, _) in LECTEURS.items()}
    attendu = {nom: voit for nom, (_, voit) in LECTEURS.items()}
    assert lu == attendu


# ── La migration 0356, sur une base à l'état de la production du 02/12/2026 ──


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

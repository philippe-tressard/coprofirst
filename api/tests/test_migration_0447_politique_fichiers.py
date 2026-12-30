"""La 0447 pose la phrase des fichiers jamais rattachés, sur la référence seulement (#4233).

Se retire une fois livrée (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

import logging

import pytest
from sqlmodel import Session

from app.models.reglages import ConfigSite
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_fichiers import AVANT_FICHIER_NON_RATTACHE, FICHIER_NON_RATTACHE
from app.utils import installation
from tests.aides_base import moteur_de_test
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
D_AVANT = DEFAULT_LEGAL[CLE]
SERVIE = D_AVANT.replace(
    AVANT_FICHIER_NON_RATTACHE, AVANT_FICHIER_NON_RATTACHE + FICHIER_NON_RATTACHE
)
FORMES = pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])


@pytest.fixture
def reference(monkeypatch):
    """Le rôle tel que la configuration le déclare, lu par la règle de l'effacement."""
    monkeypatch.setattr(installation.get_settings(), "role_installation", "reference")


def _dit(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "alembic.0447"]


@FORMES
def test_reference_aller_second_passage_et_retour(forme, reference, caplog):
    assert D_AVANT != SERVIE
    migration = charger_migration("0447")
    moteur = base_au_texte(CLE, forme(D_AVANT))
    with caplog.at_level(logging.INFO):
        for _ in range(2):  # un redémarrage la rejoue
            jouer_pas(moteur, migration.upgrade)
            assert texte_en_base(moteur, CLE) == forme(SERVIE)
    assert _dit(caplog) == []
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == forme(D_AVANT)


@pytest.mark.parametrize("role", ["replique", "", "referense"])
def test_ailleurs_que_sur_la_reference_rien_ne_change(role, monkeypatch):
    """Un rôle absent ou mal écrit n'est pas la référence."""
    monkeypatch.setattr(installation.get_settings(), "role_installation", role)
    moteur = base_au_texte(CLE, D_AVANT)
    jouer_pas(moteur, charger_migration("0447").upgrade)
    assert texte_en_base(moteur, CLE) == D_AVANT


@FORMES
def test_repere_absent_rien_ne_s_ecrit_et_le_journal_le_dit(forme, reference, caplog):
    reecrit = forme(D_AVANT.replace("Noms des tableaux importés", "Noms importés"))
    moteur = base_au_texte(CLE, reecrit)
    jouer_pas(moteur, charger_migration("0447").upgrade)
    assert texte_en_base(moteur, CLE) == reecrit
    assert len(_dit(caplog)) == 1 and "repère absent" in _dit(caplog)[0]


def test_deplacee_a_la_main_la_phrase_ne_se_double_pas(reference, caplog):
    deplacee = D_AVANT.replace("<h2>6. ", FICHIER_NON_RATTACHE + "<h2>6. ", 1)
    moteur = base_au_texte(CLE, deplacee)
    jouer_pas(moteur, charger_migration("0447").upgrade)
    assert texte_en_base(moteur, CLE) == deplacee and _dit(caplog) == []


def test_sans_texte_en_base_rien_ne_s_ecrit_et_le_journal_le_dit(reference, caplog):
    moteur = moteur_de_test()
    migration = charger_migration("0447")
    for pas in (migration.upgrade, migration.downgrade):
        jouer_pas(moteur, pas)
        with Session(moteur) as s:
            assert s.get(ConfigSite, CLE) is None
    assert len(_dit(caplog)) == 1 and "aucun texte en base" in _dit(caplog)[0]

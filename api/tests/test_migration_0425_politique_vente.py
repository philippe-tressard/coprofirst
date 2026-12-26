"""La migration 0425 pose les phrases de la vente dans le texte servi, et les retire (#4129)."""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_vente import (
    ACHETEUR_SANS_COMPTE,
    CONSERVATION_VENTES,
    PASSAGES_VENTE,
)
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
APRES = DEFAULT_LEGAL[CLE]
AVANT = APRES
for _avant, _servi in PASSAGES_VENTE:
    assert AVANT.count(_servi) == 1
    AVANT = AVANT.replace(_servi, _avant)


def _servie_en_production(texte: str) -> str:
    """Une puce y commence comme au gabarit et finit comme dans l'éditeur (lu le 26/12/2026)."""
    return forme_de_l_editeur(texte).replace("<li><p>Historique", "<li>Historique")


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur, _servie_en_production])
def test_les_phrases_entrent_une_fois_et_repartent(forme):
    migration = charger_migration("0425")
    moteur = base_au_texte(CLE, forme(AVANT))
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == forme(APRES)
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == forme(AVANT)


def test_un_passage_reecrit_par_la_copropriete_reste_le_sien():
    reecrit = AVANT.replace("en disparaît avec son compte", "est effacé avec son compte")
    moteur = base_au_texte(CLE, reecrit)
    jouer_pas(moteur, charger_migration("0425").upgrade)
    texte = texte_en_base(moteur, CLE)
    assert "est effacé avec son compte" in texte and CONSERVATION_VENTES not in texte
    assert ACHETEUR_SANS_COMPTE in texte  # les autres passages entrent quand même

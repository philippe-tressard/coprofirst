"""Un intérêt légitime se NOMME (RGPD art. 13-1-d), et l'inscription dit la base de la politique.

La politique fondait les échanges sur l'exécution d'un contrat, l'écran d'inscription toute la
gestion sur l'article 6-1-b quand la politique disait 6-1-f (#3303).
La partie « migration » se retire après la MEP.
"""

from __future__ import annotations

import re

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_bases import BASES_LEGALES, FIN_DES_DROITS, OPPOSITION
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from tests.aides_compose import RACINE
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

CLE = "politique_confidentialite"
INSCRIPTION = RACINE / "front/src/routes/auth/inscription/+page.svelte"
PROFIL = RACINE / "front/src/lib/components/DroitsRgpd.svelte"


@pytest.mark.parametrize(
    ("texte", "suite"),
    [
        (DEFAULT_LEGAL[CLE], r"intérêt légitime \(art\.\s6-1-f\)(?! à )"),
        (DEFAULT_LEGAL_EN[CLE], r"legitimate interest \(Article\s6\(1\)\(f\)\)(?! in )"),
    ],
    ids=["fr", "en"],
)
def test_chaque_interet_legitime_dit_lequel(texte, suite):
    assert "6-1-f" in texte or "6(1)(f)" in texte
    assert re.findall(suite, texte) == []


def test_aucun_traitement_ne_se_fonde_sur_un_contrat():
    """Le responsable n'a de contrat avec aucun résident : ni la politique, ni l'inscription."""
    ecran = INSCRIPTION.read_text("utf-8")
    for texte in (DEFAULT_LEGAL[CLE], DEFAULT_LEGAL_EN[CLE], ecran):
        assert not re.search(r"6[-.]1[-.]b|6\(1\)\(b\)", texte)
    assert re.search(r"6-1-f", ecran)


def test_le_droit_d_opposition_se_dit_la_ou_les_droits_se_lisent():
    assert "opposition" in PROFIL.read_text("utf-8").split('lang="fr"')[2].split("</p>")[0]


# ── La migration — se retire après la MEP ────────────────────────────────────


def _avant(forme) -> str:
    texte = DEFAULT_LEGAL[CLE]
    for ancien, neuf in BASES_LEGALES:
        assert texte.count(neuf) == 1
        texte = texte.replace(neuf, ancien)
    assert texte.count(FIN_DES_DROITS + OPPOSITION) == 1  # à part (art. 21-4)
    return forme(texte.replace(OPPOSITION, ""))


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_les_trois_lignes_se_remplacent_une_fois_et_se_defont(forme):
    m, moteur = charger_migration("0425"), base_au_texte(CLE, _avant(forme))
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, m.upgrade)
        assert texte_en_base(moteur, CLE) == forme(DEFAULT_LEGAL[CLE])
    jouer_pas(moteur, m.downgrade)
    assert texte_en_base(moteur, CLE) == _avant(forme)


def test_une_ligne_reecrite_reste_et_les_autres_changent():
    (gestion, _), *autres = BASES_LEGALES
    moteur = base_au_texte(CLE, _avant(str).replace(gestion, "<li>Notre rédaction.</li>"))
    jouer_pas(moteur, charger_migration("0425").upgrade)
    texte = texte_en_base(moteur, CLE)
    assert "<li>Notre rédaction.</li>" in texte
    assert all(neuf in texte and ancien not in texte for ancien, neuf in autres)

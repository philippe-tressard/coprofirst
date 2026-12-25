"""La migration 0415 dit, dans les mentions servies, que le relais déchiffre (#3870).

Elle ne change que la phrase, ne réécrit rien rejouée, se défait, et laisse tel quel un texte
retouché. Se retire après la MEP, avec les tests des migrations livrées.
"""

from __future__ import annotations

import pytest

from tests.aides_migrations import base_au_texte, charger_migration, jouer_pas, texte_en_base

M = charger_migration("0415")
CLE = "mentions_legales"
PAGE = "<p><em>intermédiaire technique</em> : relais des connexions. {}</p><h2>Contact</h2>"


def test_la_phrase_seule_change_et_se_defait():
    avant, apres = PAGE.format(M.ANCIENNE), PAGE.format(M.NOUVELLE)
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, M.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, M.downgrade)
    assert texte_en_base(moteur, CLE) == avant


@pytest.mark.parametrize(
    ("cle", "texte"),
    [
        (CLE, PAGE.format("Il voit passer le trafic chiffré.")),
        (CLE, ""),
        ("politique_confidentialite", PAGE.format(M.ANCIENNE)),
    ],
    ids=["retouche", "vide", "autre-page"],
)
def test_un_texte_retouche_ou_une_autre_page_ne_change_pas(cle, texte):
    moteur = base_au_texte(cle, texte)
    jouer_pas(moteur, M.upgrade)
    assert texte_en_base(moteur, cle) == texte

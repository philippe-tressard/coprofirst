"""La migration 0413 dit, dans les mentions servies, que le relais déchiffre (#3870).

Elle ne change que la phrase, ne réécrit rien rejouée, se défait, et laisse tel quel un texte
retouché. Se retire après la MEP, avec les tests des migrations livrées.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.reglages import ConfigSite
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

M = charger_migration("0413")
CLES = ("mentions_legales", "politique_confidentialite")
PAGE = "<p><em>intermédiaire technique</em> : relais des connexions. {}</p><h2>Contact</h2>"


def _servis(texte: str):
    moteur = moteur_de_test()
    with Session(moteur) as s:
        s.add_all(ConfigSite(cle=cle, valeur=texte) for cle in CLES)
        s.commit()
    return moteur


def _lus(moteur) -> list[str]:
    with Session(moteur) as s:
        return [s.get(ConfigSite, cle).valeur for cle in CLES]


def test_la_phrase_seule_change_et_se_defait():
    avant, apres = PAGE.format(M.ANCIENNE), PAGE.format(M.NOUVELLE)
    moteur = _servis(avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, M.upgrade)
        assert _lus(moteur) == [apres, avant], "une autre page a changé"
    jouer_pas(moteur, M.downgrade)
    assert _lus(moteur) == [avant, avant]


@pytest.mark.parametrize("texte", [PAGE.format("Il voit passer le trafic chiffré."), ""])
def test_un_texte_retouche_ne_change_pas(texte):
    moteur = _servis(texte)
    jouer_pas(moteur, M.upgrade)
    assert _lus(moteur) == [texte, texte]

"""Les deux motifs interdits de `ci.yml`, éprouvés sur leur forme fautive (#4063)."""

from __future__ import annotations

import sys

import pytest

from tests.aides_compose import RACINE

sys.path.insert(0, str(RACINE / "scripts" / "ci"))
import motifs_interdits as mi  # noqa: E402


@pytest.mark.parametrize(
    ("controle", "fautive", "juste"),
    [
        ("kanban", "x.filter((e) => e.statut_kanban === col.id)", "colonneDeLEvenement(e) === col"),
        ("kanban", "{ id: 'syndic', color: '#fff' },", "{ id: 'autre', color: '#fff' },"),
        ("gabarit", r"new RegExp(`<${nom}\b([^>]*)>`)", r"new RegExp(`<${nom}\\b([^>]*)>`)"),
    ],
)
def test_la_forme_fautive_est_refusee_et_la_juste_passe(controle, fautive, juste):
    assert [n for n, _ in mi.fautes(controle, f"// rien\n{fautive}\n")] == [2]
    assert mi.fautes(controle, juste) == []


def test_les_deux_controles_sont_lances_par_la_ci():
    ci = (RACINE / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for controle in mi.CONTROLES:
        assert f"python scripts/ci/motifs_interdits.py {controle}\n" in ci
    assert mi.main(["inconnu"]) == 2

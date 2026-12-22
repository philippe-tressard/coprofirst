"""Un test « du poste » ne joue pas en CI, et la CI le retire — elle ne le saute pas (#3877).

Le script partagé du hook (`~/.claude`, privé) est absent de l'exécuteur : le test qui le
compare au point 0a y sauterait, et un saut fait échouer la CI (#2952).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from tests.aides_poste import VALEURS_CI, est_en_ci, retirer_les_tests_du_poste

API = Path(__file__).resolve().parents[1]
MESURE = API.parent / "scripts" / "ci" / "mesure-postgresql.sh"
TEST_MARQUE = "test_le_script_partage_et_le_point_0a_jugent_le_retard_par_la_meme_condition"


def _item(nom: str, poste: bool):
    return SimpleNamespace(
        name=nom, get_closest_marker=lambda m: object() if poste and m == "poste" else None
    )


def _config(retires: list):
    return SimpleNamespace(
        hook=SimpleNamespace(pytest_deselected=lambda items: retires.extend(items))
    )


def test_en_ci_les_tests_du_poste_sont_retires_et_comptes():
    a, b = _item("a", False), _item("b", True)
    items, retires = [a, b], []
    retirer_les_tests_du_poste(_config(retires), items, "true")
    assert items == [a] and retires == [b]


def test_au_poste_tout_est_joue():
    a, b = _item("a", False), _item("b", True)
    for valeur in (None, "", "0", "false"):
        items, retires = [a, b], []
        retirer_les_tests_du_poste(_config(retires), items, valeur)
        assert items == [a, b] and retires == []


def test_la_lecture_de_ci_est_celle_du_script_de_la_suite():
    """`issue_sauts` (shell) et `est_en_ci` (python) disent « en CI » pour les mêmes valeurs."""
    source = MESURE.read_text(encoding="utf-8")
    lu = re.search(r'case "\$\{2:-\}" in ([^)]+)\) ;; \*\) echo 0', source)
    assert lu, "issue_sauts ne se lit plus : la lecture de CI a changé de forme"
    assert set(lu.group(1).split("|")) == set(VALEURS_CI)
    assert est_en_ci("yes") and not est_en_ci("no")  # cas zéro : la fonction discrimine


def _collecte(ci: str | None) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("CI", "TESTS_BASE_URL")}
    if ci is not None:
        env["CI"] = ci
    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_jumeaux_poste.py",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "-p",
            "no:randomly",
        ],
        cwd=API,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    return res.stdout


def test_le_test_marque_est_retire_de_la_collecte_en_ci_et_present_au_poste():
    assert TEST_MARQUE in _collecte(None), "au poste, le test doit être collecté"
    en_ci = _collecte("true")
    assert TEST_MARQUE not in en_ci, "en CI, le test du poste doit être retiré"
    assert "deselected" in en_ci, "le retrait se compte au bilan : il n'est pas silencieux"

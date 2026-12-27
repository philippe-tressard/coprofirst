"""Les tests qui se passent de base se jouent au poste avant la CI (#4214).

Ce fichier tient `aides_sans_base` : ce qui est anticipé, ce qui est rendu à la suite, et
surtout ce qui ne l'est JAMAIS — l'échec d'un test qui n'a pas demandé la base.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys

from tests.aides_poste import VALEURS_CI
from tests.aides_sans_base import RENDU, SANS_SERVEUR, rendu_a_la_suite, sans_base
from tests.conftest import racine_depot

BALAYAGES = racine_depot() / "scripts" / "ci" / "balayages.sh"
EXTENSION = "-p tests.aides_sans_base"


def _tests(source: str) -> set[str]:
    return sans_base(ast.parse(source))


def test_une_regle_pure_se_passe_de_base():
    source = (
        "from tests.aides_base import moteur_de_test\n"
        "def test_pur():\n    assert 1 + 1 == 2\n"
        "def test_en_base():\n    moteur_de_test()\n"
        "class TestPur:\n    def test_a(self):\n        pass\n"
        "def aide():\n    pass\n"
    )
    assert _tests(source) == {"test_pur", "TestPur"}


def test_ce_qui_exige_la_base_ou_juge_une_duree_reste_a_la_ci():
    pur = "def test_a():\n    pass\n"
    assert _tests(pur) == {"test_a"}
    assert not _tests("import pytest\npytestmark = pytest.mark.avec_base\n" + pur)
    assert not _tests("@pytest.mark.avec_base\n" + pur)
    assert not _tests("from tests.aides_durees import exiger_lineaire\n" + pur)


def test_un_echec_n_est_rendu_que_si_la_base_a_ete_demandee():
    assert rendu_a_la_suite(True, True, "assert 503 == 200")
    for dit in SANS_SERVEUR:
        assert rendu_a_la_suite(True, False, f"… {dit} …")
    #  🔴 Un vrai rouge reste un rouge, et un vert n'est jamais retiré.
    assert not rendu_a_la_suite(True, False, "assert 1 == 2")
    assert not rendu_a_la_suite(False, True, "")


ESSAI = """
import pytest

from tests import aides_base


def _par_un_detour():
    return getattr(aides_base, "moteur_de" + "_test")()


def test_vert():
    pass


def test_rouge():
    assert 1 == 2


def test_rouge_apres_une_base_demandee_ailleurs():
    raise ValueError("vrai defaut")


def test_demande_la_base_par_un_detour():
    _par_un_detour()


@pytest.fixture
def ligne():
    _par_un_detour()


def test_par_une_fixture(request):
    request.getfixturevalue("li" + "gne")
"""


def test_l_extension_jouee_pour_de_vrai(tmp_path):
    """Un vrai passage sans serveur : le rouge échoue, celui qui demande la base est rendu.

    Hors du dépôt : un fichier d'essai posé dans `tests/` serait lu par les balayages qui
    tournent à côté."""
    (tmp_path / "test_essai.py").write_text(ESSAI, encoding="utf-8")
    api = racine_depot() / "api"
    env = {k: v for k, v in os.environ.items() if k != "TESTS_BASE_URL"}
    options = ["-m", "sans_base", "-rs", "-p", "no:cacheprovider", "-p", "no:randomly"]
    passage = subprocess.run(
        [sys.executable, "-m", "pytest", *EXTENSION.split(), *options, str(tmp_path)],
        cwd=tmp_path,
        env={**env, "PYTHONPATH": str(api)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert "2 failed, 1 passed, 2 skipped" in passage.stdout, passage.stdout + passage.stderr
    assert RENDU in passage.stdout


def test_le_poste_les_joue_et_la_ci_non():
    """En CI, la suite les joue avec sa base : les y ajouter les jouerait deux fois."""
    script = BALAYAGES.read_text(encoding="utf-8")
    cas = re.search(r'case "\$\{CI:-\}" in\n\s+([^)]+)\) ;;\n\s+\*\)(.*?);;', script, re.DOTALL)
    assert cas, "la branche du poste ne se lit plus dans balayages.sh"
    assert set(cas.group(1).split("|")) == set(VALEURS_CI)
    assert EXTENSION in cas.group(2) and "sans_base" in cas.group(2)
    assert EXTENSION not in script.replace(cas.group(0), ""), "l'extension est jouée en CI aussi"

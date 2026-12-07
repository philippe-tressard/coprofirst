"""Les balayages du dépôt se reconnaissent seuls, et se jouent au poste (#3172).

Le rejeu au poste ne joue plus pytest (#2571) ; les balayages — les tests qui
lisent le dépôt pour refuser une copie ou une route non déclarée — ne se
voyaient donc qu'après 13 min de CI (28/11/2026, #3170 : quatre refus au premier
passage). Ils sont marqués `balayage` par le conftest d'après ce qu'ils lisent
(`aides_sources.est_un_balayage`), et `scripts/ci/balayages.sh` les joue sans
base, au poste comme en CI. Ce fichier tient le détecteur, et la déclaration
`avec_base` d'un fichier qui lit le dépôt mais exige la base.
"""

from __future__ import annotations

import ast
import pathlib

from tests.aides_sources import declare_avec_base, est_un_balayage, fonctions_qui_balaient

TESTS = pathlib.Path(__file__).resolve().parent
#: Sous ce nombre de fichiers marqués, le détecteur ne voit plus rien (153 le 30/11/2026).
PLANCHER_BALAYAGES = 100


def _tests(source: str) -> set[str]:
    return fonctions_qui_balaient(ast.parse(source))


def test_une_aide_de_lecture_appelee_directement():
    assert _tests("def test_a():\n    modules_app('routers')\n") == {"test_a"}


def test_la_porte_de_git_lit_le_depot():
    """`git ls-files` ne s'écrit que dans `conftest` (#3284) : y passer, c'est être lu."""
    assert _tests("def test_a():\n    fichiers_versionnes(relatifs=True)\n") == {"test_a"}
    assert _tests("def test_b():\n    index_versionne('*.sh')\n") == {"test_b"}


def test_ast_parse_et_glob_lisent_le_depot():
    assert _tests("import ast\ndef test_a(x):\n    ast.parse(x)\n") == {"test_a"}
    assert _tests("def test_b(p):\n    list(p.glob('*.md'))\n") == {"test_b"}


def test_par_une_fonction_ou_une_fixture_du_module():
    source = (
        "import pytest\n"
        "def _lire():\n    return modules_app()\n"
        "@pytest.fixture\ndef orphelines():\n    return _lire()\n"
        "def test_par_fixture(orphelines):\n    assert orphelines\n"
        "def test_par_fonction():\n    _lire()\n"
        "def test_sans_lecture(client):\n    client.get('/')\n"
    )
    assert _tests(source) == {"test_par_fixture", "test_par_fonction"}


def test_un_test_qui_ne_lit_rien_n_est_pas_un_balayage():
    assert _tests("def test_a(client):\n    assert client.get('/').status_code == 200\n") == set()


def test_la_declaration_avec_base_se_lit():
    assert declare_avec_base(ast.parse("import pytest\npytestmark = pytest.mark.avec_base\n"))
    assert declare_avec_base(ast.parse("pytestmark = [pytest.mark.x, pytest.mark.avec_base]\n"))
    assert not declare_avec_base(ast.parse("pytestmark = pytest.mark.x\n"))


def test_les_balayages_du_depot_sont_reconnus():
    """Cas zéro : un détecteur qui ne voit plus rien ne marquerait rien."""
    marques = [p for p in sorted(TESTS.glob("test_*.py")) if est_un_balayage(str(p))]
    assert len(marques) >= PLANCHER_BALAYAGES, (
        f"{len(marques)} fichier(s) de balayage reconnus (plancher {PLANCHER_BALAYAGES}) : "
        "le détecteur d'`aides_sources` ne lit plus ce que lisent les tests."
    )
    #  Les balayages qui ont coûté un tour de CI : trois à #3170, un à #3278 (#3284).
    for nom in (
        "test_aides_de_tests_source_unique",
        "test_appels_visibilite",
        "test_endpoints_orphelins",
        "test_hotes_fictifs",
    ):
        assert est_un_balayage(str(TESTS / f"{nom}.py")), f"{nom} n'est plus reconnu comme balayage"


def test_une_declaration_avec_base_qui_ne_sert_plus_est_refusee():
    """`avec_base` ne se déclare que sur un fichier qui lit le dépôt : sinon elle
    est périmée, et elle ferait croire à une exception."""
    perimees = []
    for p in sorted(TESTS.glob("test_*.py")):
        arbre = ast.parse(p.read_text(encoding="utf-8"))
        if declare_avec_base(arbre) and not fonctions_qui_balaient(arbre):
            perimees.append(p.name)
    assert not perimees, (
        f"`avec_base` déclaré sans lecture du dépôt : {perimees} — retirer la ligne."
    )

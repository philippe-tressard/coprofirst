"""Les balayages du dépôt se reconnaissent seuls, et se jouent au poste (#3172).

Le rejeu au poste ne joue plus pytest (#2571) ; les balayages — les tests qui
lisent le dépôt pour refuser une copie ou une route non déclarée — ne se
voyaient donc qu'après 13 min de CI (28/11/2026, #3170 : quatre refus au premier
passage). Ils sont marqués `balayage` par le conftest d'après ce qu'ils lisent
(`aides_balayages.est_un_balayage`), et `scripts/ci/balayages.sh` les joue sans
base, au poste comme en CI. Ce fichier tient le détecteur, la déduction de la base, et la
déclaration `avec_base` de ce qu'elle ne voit pas (#4003).
"""

from __future__ import annotations

import ast
import pathlib

import pytest

from tests import aides_balayages
from tests.aides_balayages import (
    balayages_de,
    declare_avec_base,
    est_un_balayage,
    fonctions_qui_balaient,
    fonctions_qui_prennent_la_base,
    declares_avec_base,
)

TESTS = pathlib.Path(__file__).resolve().parent
#: Sous ce nombre de fichiers marqués, le détecteur ne voit plus rien (153 le 30/11/2026 ;
#: 249 le 13/12/2026, la lecture d'un fichier nommé reconnue, #3444 ; 293 le 24/12/2026,
#: les aides suivies d'un module à l'autre, #4003).
PLANCHER_BALAYAGES = 270


def _tests(source: str) -> set[str]:
    return fonctions_qui_balaient(ast.parse(source))


def test_une_aide_de_lecture_appelee_directement():
    source = "from tests.aides_sources import modules_app\n"
    assert _tests(source + "def test_a():\n    modules_app('routers')\n") == {"test_a"}


def test_la_porte_de_git_lit_le_depot():
    """`git ls-files` ne s'écrit que dans `conftest` (#3284) : y passer, c'est être lu."""
    source = "from tests.conftest import fichiers_versionnes, index_versionne\n"
    assert _tests(source + "def test_a():\n    fichiers_versionnes(relatifs=True)\n") == {"test_a"}
    assert _tests(source + "def test_b():\n    index_versionne('*.sh')\n") == {"test_b"}


def test_ast_parse_et_glob_lisent_le_depot():
    assert _tests("import ast\ndef test_a(x):\n    ast.parse(x)\n") == {"test_a"}
    assert _tests("def test_b(p):\n    list(p.glob('*.md'))\n") == {"test_b"}


def test_lire_un_fichier_nomme_du_depot():
    """Un chemin ancré à `__file__` ou à `racine_depot()` — directement, par un nom du
    module, une variable locale ou un nom importé d'une aide des tests (#3444)."""
    assert _tests("def test_a():\n    (racine_depot() / 'Caddyfile').read_text()\n") == {"test_a"}
    source = (
        "import pathlib\n"
        "RACINE = pathlib.Path(__file__).resolve().parents[2]\n"
        "COMPOSE = RACINE / 'docker-compose.yml'\n"
        "def test_par_nom():\n    COMPOSE.read_text()\n"
        "def test_par_locale():\n    p = RACINE / 'x'\n    with p.open() as f:\n        f.read()\n"
        "def test_par_open():\n    open(RACINE / 'x').read()\n"
        "def test_tmp(tmp_path):\n    (tmp_path / 'x').read_text()\n"
    )
    assert _tests(source) == {"test_par_nom", "test_par_locale", "test_par_open"}
    assert _tests(
        "from tests.aides_sources import APP\ndef test_a():\n    (APP / 'x').read_text()\n"
    ) == {"test_a"}


@pytest.fixture
def aides(monkeypatch, tmp_path):
    """Pose un jeu d'aides d'essai à la place de celles du dépôt : `aides(nom=source)`."""
    caches = (
        aides_balayages._ancres_du_module,
        aides_balayages._module_des_tests,
        aides_balayages._fixtures_renommees,
    )

    def poser(**sources: str) -> None:
        for nom, source in sources.items():
            (tmp_path / f"{nom}.py").write_text(source, encoding="utf-8")
        monkeypatch.setattr(aides_balayages, "TESTS", tmp_path)
        for cache in caches:
            cache.cache_clear()

    yield poser
    for cache in caches:
        cache.cache_clear()


def test_un_nom_ancre_se_suit_d_aide_en_aide(aides):
    """Une aide qui DÉRIVE un chemin d'un nom importé d'une autre aide l'ancre aussi."""
    aides(
        aides_a="import pathlib\nAPP = pathlib.Path(__file__)\n",
        aides_b="from tests.aides_a import APP\nRACINE = APP.parent\n",
    )
    source = "from tests.aides_b import RACINE\ndef test_a():\n    (RACINE / 'x').read_text()\n"
    assert _tests(source) == {"test_a"}


def test_une_aide_NEUVE_qui_lit_le_depot_est_reconnue_seule(aides):
    """Le cas du 24/12/2026 (#4003) : l'aide n'était dans aucune liste, le test passait à
    côté du rejeu. Elle se suit à deux modules de distance, quelle que soit l'écriture."""
    aides(
        aides_lire="import ast\ndef arbres(t):\n    return ast.parse(t)\n",
        aides_neuve=(
            "from tests.aides_lire import arbres\n"
            "def relever():\n    return arbres('x')\n"
            "TABLE = relever()\n"
            "def compter(x):\n    return len(x)\n"
        ),
    )
    for ecriture in (
        "from tests.aides_neuve import relever\ndef test_a():\n    relever()\n",
        "from tests.aides_neuve import relever as r\ndef test_a():\n    map(r, [])\n",
        "from tests import aides_neuve\ndef test_a():\n    aides_neuve.relever()\n",
        "import tests.aides_neuve as n\ndef test_a():\n    n.relever()\n",
        "def test_a():\n    from tests.aides_neuve import relever\n    relever()\n",
        "from tests.aides_neuve import TABLE\ndef test_a():\n    assert TABLE\n",
        "from tests.aides_neuve import relever\nICI = relever()\ndef test_a():\n    assert ICI\n",
    ):
        assert _tests(ecriture) == {"test_a"}, ecriture
    #  L'aide voisine, qui ne lit rien, ne fait pas un balayage.
    assert not _tests("from tests.aides_neuve import compter\ndef test_a():\n    compter([])\n")


def test_deux_aides_qui_s_importent_l_une_l_autre_ne_bouclent_pas(aides):
    aides(
        aides_a="from tests.aides_b import b\ndef a():\n    b()\n",
        aides_b="def b():\n    from tests.aides_a import a\n    a()\n",
    )
    assert not _tests("from tests.aides_a import a\ndef test_a():\n    a()\n")


def test_la_base_se_deduit_et_le_fichier_devient_mixte(aides):
    """Seuls les tests qui prennent la base quittent les balayages : le fichier de la
    cloche mêle les deux, et le déclarer entier rendait au silence ce qu'il refuse."""
    aides(
        aides_base="def url_des_tests():\n    ...\ndef moteur():\n    url_des_tests()\n",
        conftest=(
            "import pytest\nfrom tests.aides_base import moteur\n"
            "@pytest.fixture\ndef session():\n    moteur()\n"
        ),
        aides_registre=(
            "import pytest\nfrom tests.aides_base import moteur\n"
            "@pytest.fixture(name='registre')\ndef registre_fixture():\n    moteur()\n"
        ),
    )
    source = (
        "import ast, pytest\n"
        "from app.database import engine\n"
        "from tests.aides_base import moteur\n"
        "from tests.aides_registre import registre_fixture\n"
        "def lire():\n    ast.parse('')\n"
        "def test_lit():\n    lire()\n"
        "def test_par_appel():\n    lire(), moteur()\n"
        "def test_par_fixture(session):\n    lire()\n"
        "def test_par_fixture_renommee(registre):\n    lire()\n"
        "@pytest.mark.usefixtures('session')\ndef test_par_usefixtures():\n    lire()\n"
        "def test_par_le_moteur():\n    lire(), engine\n"
        "@pytest.mark.parametrize('session, x', [])\n"
        "def test_un_parametre_homonyme(session, x):\n    lire()\n"
        #  L'argument d'une fonction ordinaire n'est pas une fixture.
        "def relever(session):\n    lire()\n"
        "def test_un_argument_homonyme():\n    relever(None), (lambda session: session)\n"
        "def test_ni_l_un_ni_l_autre():\n    pass\n"
    )
    lisent_sans_base = {"test_lit", "test_un_parametre_homonyme", "test_un_argument_homonyme"}
    assert balayages_de(ast.parse(source)) == (False, lisent_sans_base)
    #  Sans aucun test qui prend la base, tout le fichier est joué au poste.
    assert balayages_de(ast.parse("import ast\ndef test_a():\n    ast.parse('')\n"))[0]


def test_les_deux_portes_existent():
    """Renommée, une porte ne se suivrait plus : la déduction se tairait sans un mot."""
    for module, fonction in (aides_balayages.PORTE_DE_GIT, aides_balayages.PORTE_DE_LA_BASE):
        arbre = ast.parse((TESTS / f"{module}.py").read_text(encoding="utf-8"))
        assert fonction in {n.name for n in arbre.body if isinstance(n, ast.FunctionDef)}


def test_par_une_fonction_ou_une_fixture_du_module():
    source = (
        "import pytest\n"
        "from tests.aides_sources import modules_app\n"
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
    un_test = ast.parse("@pytest.mark.avec_base\ndef test_a():\n    ast.parse('')\n")
    assert declares_avec_base(un_test) == {"test_a"}
    assert balayages_de(un_test) == (False, set())


def test_les_balayages_du_depot_sont_reconnus():
    """Cas zéro : un détecteur qui ne voit plus rien ne marquerait rien."""
    marques = [p for p in sorted(TESTS.glob("test_*.py")) if est_un_balayage(str(p))]
    assert len(marques) >= PLANCHER_BALAYAGES, (
        f"{len(marques)} fichier(s) de balayage reconnus (plancher {PLANCHER_BALAYAGES}) : "
        "le détecteur d'`aides_balayages` ne lit plus ce que lisent les tests."
    )
    #  Les balayages qui ont coûté un tour de CI : trois à #3170, un à #3278 (#3284).
    for nom in (
        "test_aides_de_tests_source_unique",
        "test_appels_visibilite",
        "test_endpoints_orphelins",
        "test_hotes_fictifs",
    ):
        assert est_un_balayage(str(TESTS / f"{nom}.py")), f"{nom} n'est plus reconnu comme balayage"
    #  Et ceux de #4003, dans un fichier qui prend aussi la base : le test, pas le fichier.
    for nom, test in (
        ("test_cloche_langue", "test_les_textes_dynamiques_sont_declares_sous_plafond"),
        ("test_passkeys", "test_qui_ouvre_une_session_sur_une_preuve_juge_d_abord_le_compte"),
    ):
        chemin = str(TESTS / f"{nom}.py")
        assert est_un_balayage(chemin, test), f"{nom}::{test} n'est plus reconnu"
        assert not est_un_balayage(chemin), f"{nom} prend la base : il n'est pas joué entier"


def test_une_declaration_avec_base_qui_ne_sert_plus_est_refusee():
    """`avec_base` ne se déclare que sur un fichier qui lit le dépôt : sinon elle
    est périmée, et elle ferait croire à une exception."""
    perimees = []
    for p in sorted(TESTS.glob("test_*.py")):
        arbre = ast.parse(p.read_text(encoding="utf-8"))
        lecteurs = fonctions_qui_balaient(arbre)
        if declare_avec_base(arbre) and not lecteurs:
            perimees.append(p.name)
        #  Sur un test : inutile s'il ne lit pas le dépôt, ou si sa base se déduit.
        deduits = fonctions_qui_prennent_la_base(arbre)
        perimees += [
            f"{p.name}::{t}"
            for t in sorted(declares_avec_base(arbre))
            if t not in lecteurs or t in deduits
        ]
    assert not perimees, (
        f"`avec_base` déclaré sans lecture du dépôt : {perimees} — retirer la ligne."
    )

"""Le plafond de clones Python tient, et son outil sait VRAIMENT en voir un (#1564).

Deux choses se vérifient ici, parce qu'un contrôle vert peut mentir :

1. **la décision** (`verdict`) — pure, sans outil : au-dessus du plafond, en
   dessous, égal, inconnu ;
2. **le cas zéro** (`standards/04` §2) — jscpd compte bien un clone planté.
   Sans lui, un `jscpd` qui ne lirait rien rendrait « 0 clone » et le plafond
   n'échouerait jamais : c'est la forme silencieuse du faux vert.

La mesure du dépôt lui-même — `api/app`, `api/tests` (#3462), `front/scripts` et
`front/e2e` (#3450), `front/src` (#3462), chacun son plafond —
est faite par le job `lint-backend` (`python scripts/ci/clones_python.py`), pas ici : elle dépend d'un Node que les
tests unitaires n'ont pas à exiger.
"""

import pathlib
import shutil
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ci"))
import clones_python as clones  # noqa: E402


PLAFONDS = sorted(clones.PLAFONDS.items())


@pytest.mark.parametrize(("cible", "plafond"), PLAFONDS)
def test_au_dessus_du_plafond_echoue(cible, plafond):
    code, message = clones.verdict(plafond + 1, plafond, cible)
    assert code == 1 and "AJOUTÉE" in message and f"`{cible}`" in message


@pytest.mark.parametrize(("cible", "plafond"), PLAFONDS)
def test_en_dessous_du_plafond_echoue_aussi(cible, plafond):
    """Sinon la marge libérée par une factorisation resservirait à un nouveau clone."""
    code, message = clones.verdict(plafond - 1, plafond, cible)
    assert code == 1 and f"baisser PLAFONDS[{cible!r}]" in message


@pytest.mark.parametrize(("cible", "plafond"), PLAFONDS)
def test_egal_au_plafond_passe(cible, plafond):
    assert clones.verdict(plafond, plafond, cible)[0] == 0


def test_un_dossier_sans_langage_declare_est_inconnu():
    """Un dossier ajouté à PLAFONDS sans LANGAGES : INCONNU, jamais une trace."""
    assert clones.langage("ailleurs/x") is None
    assert clones.mesurer("ailleurs/x") is None


def test_mesure_impossible_est_inconnue_jamais_ok():
    code, message = clones.verdict(None)
    assert code == 2 and "INCONNU" in message


def test_chaque_dossier_a_son_plafond_son_langage_et_existe():
    """`api/tests` n'avait aucun plafond (#3462), ni les contrôles et les specs du front
    (#3450), ni le front servi (#3462) : 48, 150, 62 et 67 clones que rien ne comptait."""
    assert {"api/app", "api/tests", "front/scripts", "front/e2e", "front/src"} <= set(
        clones.PLAFONDS
    )
    assert clones.PLAFONDS["api/app"] == clones.PLAFOND_CLONES
    depot = pathlib.Path(__file__).resolve().parents[2]
    assert all((depot / cible).is_dir() for cible in clones.PLAFONDS)
    assert {c: clones.langage(c) for c in clones.PLAFONDS} == {
        "api/app": "python",
        "api/tests": "python",
        "front/scripts": "javascript",
        "front/e2e": "typescript",
        "front/src": "svelte,typescript,css",
    }


@pytest.mark.skipif(
    shutil.which("npx") is None, reason="Node absent : le cas zéro n'est pas mesurable"
)
def test_cas_zero_jscpd_voit_un_clone_plante(tmp_path):
    """Deux fichiers qui recopient la même fonction : l'outil DOIT en compter un."""
    corps = "\n".join(
        f"    resultat_{i} = valeur_{i} * coefficient_{i} + decalage_{i}" for i in range(12)
    )
    for nom in ("a.py", "b.py"):
        (tmp_path / nom).write_text(
            f"def calcul(valeur_0, coefficient_0):\n{corps}\n    return 1\n", "utf-8"
        )
    assert clones.mesurer(".", tmp_path, "python") == 1
    #  Et un dossier sans clone en compte zéro : l'outil ne répond pas « 1 » à tout.
    (tmp_path / "b.py").write_text("def autre():\n    return 'rien de commun'\n", "utf-8")
    assert clones.mesurer(".", tmp_path, "python") == 0


@pytest.mark.skipif(
    shutil.which("npx") is None, reason="Node absent : le cas zéro n'est pas mesurable"
)
def test_cas_zero_jscpd_voit_un_clone_javascript(tmp_path):
    """Le front se lit en JavaScript (#3450) : le même cas zéro, dans son langage."""
    corps = "\n".join(f"\tconst r{i} = v{i} * c{i} + d{i};" for i in range(12))
    for nom in ("a.mjs", "b.mjs"):
        (tmp_path / nom).write_text(
            f"export function f(v0, c0) {{\n{corps}\n\treturn 1;\n}}\n", "utf-8"
        )
    assert clones.mesurer(".", tmp_path, "javascript") == 1

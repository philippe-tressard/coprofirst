"""Une MEP ne rejoue pas ce que son lot vient de passer, et rien d'autre ne saute (#4215).

Le juge (`scripts/ci/arbre_du_lot.py`) est éprouvé par son autotest. Ce fichier tient son
BRANCHEMENT, où se cacherait un faux vert : ce qui lit la version joue toujours, une preuve
absente fait tout jouer, et un saut n'est vert que sous la preuve qui le nomme.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys

import pytest
import yaml

from tests.aides_version import aides_importees, lit_la_version, nomme_la_version
from tests.conftest import racine_depot

RACINE = racine_depot()
FLUX = RACINE / ".github" / "workflows"
CI = RACINE / "scripts" / "ci"
ACTION = "./.github/actions/arbre-du-lot"


def _jobs(nom: str) -> dict:
    return yaml.safe_load((FLUX / nom).read_text(encoding="utf-8"))["jobs"]


def _pas_du_juge(job: dict) -> dict:
    (pas,) = [e for e in job["steps"] if e.get("uses") == ACTION]
    return pas


def test_l_autotest_du_juge_passe():
    r = subprocess.run(
        [sys.executable, str(CI / "arbre_du_lot.py"), "--selftest"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0 and "ÉCHEC" not in r.stdout, r.stdout + r.stderr


def test_l_action_rend_chaque_preuve_du_juge():
    sys.path.insert(0, str(CI))
    try:
        import arbre_du_lot
    finally:
        sys.path.pop(0)
    chemin = RACINE / ".github" / "actions" / "arbre-du-lot" / "action.yml"
    sorties = yaml.safe_load(chemin.read_text(encoding="utf-8"))["outputs"]
    assert set(sorties) == {*arbre_du_lot.PREUVES, "e2e-frontend"}
    for nom, sortie in sorties.items():
        assert sortie["value"] == f"${{{{ steps.juge.outputs['{nom}'] }}}}"


def test_la_suite_avancee_existe_sous_le_nom_que_le_juge_ecarte():
    """Le juge sépare les tranches par leur NOM : renommées, la suite avancée passerait pour
    ordinaire, et le lot — qui ne la joue pas — ne prouverait plus rien."""
    source = (CI / "arbre_du_lot.py").read_text(encoding="utf-8")
    mot = re.search(r'^AVANCEE = "(.+)"$', source, re.MULTILINE)
    assert mot, "AVANCEE ne se lit plus dans arbre_du_lot.py"
    tranches = _jobs("ci.yml")["e2e-frontend"]["strategy"]["matrix"]["tranche"]
    for t in tranches:
        assert (mot.group(1) in t["nom"]) == bool(t.get("avance_jours")), t["nom"]


def test_les_tranches_de_navigateur_lisent_la_preuve_du_lot():
    jobs = _jobs("ci.yml")
    pas = _pas_du_juge(jobs["arbre"])
    assert "if" not in pas and "continue-on-error" not in pas
    sorties = jobs["arbre"]["outputs"]
    assert sorties["e2e-ordinaire"] == f"${{{{ steps.{pas['id']}.outputs['e2e-ordinaire'] }}}}"
    lue = jobs["e2e-frontend"]["env"]["E2E_ORDINAIRE_PROUVEE"]
    assert lue == "${{ needs.arbre.outputs['e2e-ordinaire'] }}"
    assert '"${E2E_ORDINAIRE_PROUVEE:-}"' in (CI / "tranche-e2e.sh").read_text(encoding="utf-8")


def test_la_suite_pytest_ne_saute_que_sous_la_preuve_du_lot():
    jobs = _jobs("postgresql.yml")
    pas = _pas_du_juge(jobs["lot"])
    assert "if" not in jobs["lot"] and "if" not in pas
    sortie = f"${{{{ steps.{pas['id']}.outputs['suite-pytest'] }}}}"
    assert jobs["lot"]["outputs"]["suite-pytest"] == sortie
    for droit in ("actions", "pull-requests"):
        assert jobs["lot"]["permissions"][droit] == "read", f"le juge lit sans {droit}"
    verdict = jobs["mesure"]
    assert set(verdict["needs"]) == {"lot", "version", "tranches"} and verdict["if"] == "always()"
    (juge,) = [e for e in verdict["steps"] if "verdict-pytest" in str(e.get("uses"))]
    assert juge["with"]["controles"] == "${{ needs.version.result }}"
    attendu = "${{ needs.lot.outputs['suite-pytest'] == 'oui' && 'lot' || '' }}"
    assert juge["with"]["deja_vert"] == attendu


def test_ce_qui_lit_la_version_joue_a_chaque_mep():
    version = _jobs("postgresql.yml")["version"]
    assert "if" not in version and "needs" not in version, "il joue toujours, sans attendre"
    pas = [e for e in version["steps"] if "-m lit_la_version" in str(e.get("run", ""))]
    assert len(pas) == 1 and "if" not in pas[0]
    assert version["env"]["TESTS_BASE_URL"].startswith("postgresql+psycopg://")
    #  Le contrat s'éprouve contre la version livrée : le lecteur connu, cas témoin.
    assert lit_la_version(RACINE / "api" / "tests" / "test_contrat_api.py")
    assert not lit_la_version(RACINE / "api" / "tests" / "test_ticket_confidentiel.py")


@pytest.mark.parametrize(
    ("source", "attendu"),
    [
        ('P = RACINE / "front" / "package.json"', True),
        ('P = "front/package-lock.json"', True),
        ('"""Lit front/package.json."""\nP = 1', False),
        ("# front/package.json\nP = 1", False),
        ('def f():\n    """package.json"""\n    return "package.json"', True),
    ],
)
def test_un_lecteur_se_reconnait_a_son_code_pas_a_sa_prose(source, attendu):
    assert nomme_la_version(ast.parse(source)) is attendu


def test_un_lecteur_se_suit_a_travers_les_aides():
    source = "from tests.aides_x import f\nfrom tests import aides_y\nimport tests.aides_z\n"
    assert aides_importees(ast.parse(source)) == {"aides_x", "aides_y", "aides_z"}
    #  `aides_contractions` lit la version ; qui l'importe la lit donc.
    assert lit_la_version(RACINE / "api" / "tests" / "test_migrations_compatibles.py")

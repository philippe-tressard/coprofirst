"""Les étapes recopiées entre workflows tiennent sous leur plafond (#3471).

La décision (`verdict`) est pure ; le cas zéro prouve que le relevé voit vraiment une
copie — sinon un relevé qui ne lirait rien rendrait « 0 copie » et le plafond
n'échouerait jamais. La mesure du dépôt est la dernière : c'est elle qui refuse la
dix-septième « Alerte d'échec ».
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ci"))
import etapes_recopiees as er  # noqa: E402


def test_la_decision():
    assert er.verdict(er.PLAFOND, er.PLAFOND)[0] == 0
    code, message = er.verdict(er.PLAFOND + 1, er.PLAFOND)
    assert code == 1 and "AJOUTÉE" in message
    code, message = er.verdict(er.PLAFOND - 1, er.PLAFOND)
    assert code == 1 and f"baisser PLAFOND à {er.PLAFOND - 1}" in message
    assert er.verdict(None, er.PLAFOND)[0] == 2


def test_le_releve_voit_une_copie_et_ignore_l_appel_d_une_action_locale():
    alerte = {"if": "failure()", "run": "python3 signaler.py --signaler"}
    locale = {"if": "failure()", "uses": "./.github/actions/alerte-echec"}
    workflows = {
        "a.yml": {"jobs": {"x": {"steps": [{"name": "Alerte", **alerte}, locale]}}},
        "b.yml": {"jobs": {"y": {"steps": [{"name": "Autre nom", **alerte}, locale]}}},
    }
    trouves = er.groupes(workflows)
    assert list(trouves.values()) == [["a.yml:x", "b.yml:y"]]  # le nom ne compte pas
    assert er.copies(trouves) == 1  # l'appel local, répété, n'en est pas une


def test_le_depot_tient_son_plafond():
    workflows = er.lire_workflows()
    assert len(workflows) >= 8, "relevé des workflows vide : contrôle impossible"
    code, message = er.verdict(er.copies(er.groupes(workflows)), er.PLAFOND)
    assert code == 0, message

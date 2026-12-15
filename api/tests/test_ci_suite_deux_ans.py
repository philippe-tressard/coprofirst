"""La suite jouée deux ans plus tard est une porte avant la production (#3454).

Arbitrage de la coordination, 13/12/2026 : pas à chaque PR de lot, mais sur toute PR
vers `main`, chaque nuit sur `main` (le rouge ouvre un ticket) et à la demande. La
décision est une fonction pure, `scripts/ci/tranche-e2e.sh` ; ce fichier tient son
BRANCHEMENT : une condition mal écrite donnerait des tests sautés et une tranche verte.
"""

import yaml

from tests.conftest import racine_depot

CI = racine_depot() / ".github" / "workflows" / "ci.yml"
DECISION = "steps.decision.outputs.joue == 'oui'"


def _flux() -> dict:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))


def _declencheurs(flux: dict) -> dict:
    #  PyYAML lit la clé `on` comme le booléen True.
    return flux.get("on") or flux.get(True) or {}


def test_la_nuit_joue_ci_sur_main():
    assert (_declencheurs(_flux()).get("schedule") or [{}])[0].get("cron"), "aucun passage la nuit"


def test_la_nuit_ne_partage_pas_la_file_du_push_de_main():
    groupe = _flux()["concurrency"]["group"]
    assert "github.event_name == 'schedule'" in groupe, groupe


def test_la_nuit_ne_saute_pas_e2e_sur_l_arbre_deja_juge():
    #  L'arbre de la nuit est celui du dernier push de `main`, déjà jugé : sans ce
    #  contournement, la nuit ne jouerait rien, en vert.
    condition = _flux()["jobs"]["e2e-frontend"]["if"]
    assert "github.event_name == 'schedule'" in condition, condition


def test_chaque_etape_de_la_tranche_suit_la_decision():
    etapes = _flux()["jobs"]["e2e-frontend"]["steps"]
    noms = [e.get("name") or e.get("uses") for e in etapes]
    (indice,) = [i for i, e in enumerate(etapes) if e.get("id") == "decision"]
    assert "tranche-e2e.sh decider" in etapes[indice]["run"]
    assert indice == 1, f"la décision suit l'extraction du dépôt, et précède tout : {noms}"
    for etape in etapes[indice + 1 :]:
        if etape.get("name") == "Alerte d'échec":
            assert etape["if"] == "failure()"
            continue
        assert DECISION in str(etape.get("if", "")), (
            f"« {etape.get('name')} » ne suit pas la décision"
        )


def test_le_juge_lit_l_etape_des_tests_de_chaque_tranche():
    import sys

    sys.path.insert(0, str(racine_depot() / "scripts" / "ci"))
    from arbre_deja_vert import JOBS_REQUIS

    etape = JOBS_REQUIS["e2e-frontend"]["etape_tranche"]
    noms = [e.get("name") for e in _flux()["jobs"]["e2e-frontend"]["steps"]]
    assert etape in noms, f"« {etape} » absente du job : le juge ne la trouverait jamais"


def test_les_tranches_avancees_existent():
    tranches = _flux()["jobs"]["e2e-frontend"]["strategy"]["matrix"]["tranche"]
    avancees = [t for t in tranches if t.get("avance_jours")]
    assert len(avancees) >= 1 and all(t["avance_jours"] >= 730 for t in avancees), avancees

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


#  🔒 Le cache de Playwright (paquets apt, navigateurs) n'est relu par une PR que sous
#  sa propre ref ou sous `main`, la branche par défaut. Le push de `main` saute la suite
#  (arbre déjà jugé) : seule la NUIT peut l'écrire sous `main`, et seulement pour un
#  navigateur dont une tranche y joue. Le 15/12/2026, aucune tranche WebKit ne jouait la
#  nuit : la clé `webkit` n'existait sous aucune ref partagée, et deux PR ont expiré à
#  12 min sur un miroir apt lent, cache manqué (#3454, #3599, #3585).
TRANCHE_E2E = racine_depot() / "scripts" / "ci" / "tranche-e2e.sh"


def _tranches() -> list[dict]:
    return _flux()["jobs"]["e2e-frontend"]["strategy"]["matrix"]["tranche"]


def _joue_la_nuit(tranche: dict) -> bool:
    import os
    import subprocess

    env = {
        **os.environ,
        "E2E_AVANCE_JOURS": str(tranche.get("avance_jours") or ""),
        "E2E_NAVIGATEURS": tranche["navigateurs"],
        "GITHUB_EVENT_NAME": "schedule",
        "GITHUB_BASE_REF": "",
    }
    env.pop("GITHUB_OUTPUT", None)
    sortie = subprocess.run(
        ["bash", str(TRANCHE_E2E), "decider"], env=env, capture_output=True, text=True, check=True
    ).stdout
    assert "joue=oui" in sortie or "joue=non" in sortie, sortie
    return "joue=oui" in sortie


def test_chaque_navigateur_a_une_tranche_qui_joue_la_nuit():
    navigateurs = {t["navigateurs"] for t in _tranches()}
    sans_nuit = sorted(
        n
        for n in navigateurs
        if not any(_joue_la_nuit(t) for t in _tranches() if t["navigateurs"] == n)
    )
    assert not sans_nuit, (
        f"aucune tranche ne joue la nuit pour {sans_nuit} : son cache ne s'écrit jamais "
        "sous `main`, et chaque PR le retélécharge — l'ajouter à AMORCES_DE_NUIT "
        "(`tranche-e2e.sh`)"
    )


def test_la_cle_du_cache_nomme_le_navigateur_de_la_tranche():
    (etape,) = [
        e
        for e in _flux()["jobs"]["e2e-frontend"]["steps"]
        if "actions/cache" in str(e.get("uses", "")) and "ms-playwright" in str(e.get("with"))
    ]
    assert "matrix.tranche.navigateurs" in etape["with"]["key"], etape["with"]["key"]


def test_une_amorce_de_nuit_sert():
    import subprocess

    amorces = subprocess.run(
        ["bash", str(TRANCHE_E2E), "amorces"], capture_output=True, text=True, check=True
    ).stdout.split()
    assert amorces, "AMORCES_DE_NUIT est vide : le test précédent dit si c'est voulu"
    for navigateur in amorces:
        tranches = [t for t in _tranches() if t["navigateurs"] == navigateur]
        assert tranches, f"« {navigateur} » n'a plus de tranche : l'amorce est morte"
        assert not any(t.get("avance_jours") for t in tranches), (
            f"« {navigateur} » a une tranche avancée, qui joue déjà la nuit : l'amorce "
            "rejouerait ses tranches ordinaires pour rien"
        )

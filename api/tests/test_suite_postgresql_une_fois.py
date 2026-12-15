"""La suite pytest tourne sur PostgreSQL, UNE fois par événement de CI (#2004).

Deux checks REQUIS de `main` la portent, et aucun ne se renomme sans toucher la
protection de branche :

- « Tests Python (pytest) » (`ci.yml`) la joue pour les PR vers `dev` et le
  lancement à la main ;
- « Suite pytest sur PostgreSQL » (`postgresql.yml`) la joue pour ce qui vise
  `main` — PR et push.

La condition de l'étape de `ci.yml` n'a de sens que contre les déclencheurs de
`postgresql.yml` : l'un change sans l'autre, et la suite tourne deux fois — ou,
pire, ne tourne plus pour `main` derrière un check vert.

Un balayage n'est joué que par un pas (#3461) : dans le job de `ci.yml`, le pas
« Balayages du dépôt » (`balayages.sh`) les joue avant la suite, qui les exclut sur
la déclaration `BALAYAGES_DEJA_JOUES=oui` — et seulement là où ce pas a tourné.
`postgresql.yml` n'a pas ce pas : sa suite les joue tous.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from tests.aides_compose import declencheurs

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
SCRIPT = "scripts/ci/mesure-postgresql.sh"
BALAYAGES = "scripts/ci/balayages.sh"
DECLARATION = "BALAYAGES_DEJA_JOUES"
CONDITION_CI = "github.base_ref == 'dev' || github.event_name == 'workflow_dispatch'"


def _flux(nom: str) -> dict:
    return yaml.safe_load((WORKFLOWS / nom).read_text(encoding="utf-8"))


def _job(flux: dict, nom: str) -> dict:
    jobs = [j for j in flux["jobs"].values() if j.get("name") == nom]
    assert len(jobs) == 1, f"le job « {nom} » — check requis de main — a disparu ou est doublé"
    return jobs[0]


def _etape_suite(job: dict) -> dict:
    etapes = [e for e in job["steps"] if SCRIPT in str(e.get("run", ""))]
    assert len(etapes) == 1, f"{SCRIPT} doit être lancé par une étape et une seule"
    return etapes[0]


def test_postgresql_yml_joue_la_suite_pour_main_seulement():
    flux = _flux("postgresql.yml")
    on = declencheurs(flux)
    assert on["push"]["branches"] == ["main"]
    assert on["pull_request"]["branches"] == ["main"]
    job = _job(flux, "Suite pytest sur PostgreSQL")
    etape = _etape_suite(job)
    assert "if" not in etape and "if" not in job, "la suite y tourne sans condition"
    assert etape["env"]["TESTS_BASE_URL"].startswith("postgresql+psycopg://")


def test_ci_yml_joue_la_suite_quand_postgresql_yml_ne_tourne_pas():
    flux = _flux("ci.yml")
    assert "dev" in declencheurs(flux)["pull_request"]["branches"]
    job = _job(flux, "Tests Python (pytest)")
    etape = _etape_suite(job)
    assert etape.get("if") == CONDITION_CI, (
        f"l'étape de la suite doit tourner exactement quand postgresql.yml ne tourne pas : "
        f"`if: {CONDITION_CI}`"
    )
    #  Au niveau du job : le rejeu du poste ne lit que l'`env:` des étapes.
    assert job["env"]["TESTS_BASE_URL"].startswith("postgresql+psycopg://")
    assert "TESTS_BASE_URL" not in etape.get("env", {})
    assert "postgres" in job.get("services", {}), "la suite n'a pas de serveur PostgreSQL"


def fautes_balayages(job: dict) -> list[str]:
    """PURE. Un balayage est joué par un pas et un seul, dans ce job."""
    etapes = job.get("steps") or []
    indices = [i for i, e in enumerate(etapes) if BALAYAGES in str(e.get("run", ""))]
    suite = next(i for i, e in enumerate(etapes) if SCRIPT in str(e.get("run", "")))
    declare = (etapes[suite].get("env") or {}).get(DECLARATION) == "oui"
    if not indices:
        return [f"{DECLARATION} sans pas `{BALAYAGES}` : aucun balayage joué"] if declare else []
    if len(indices) > 1 or indices[0] > suite or "if" in etapes[indices[0]]:
        return [f"`{BALAYAGES}` doit tourner une fois, sans condition, AVANT la suite"]
    return [] if declare else [f'la suite rejoue les balayages : `{DECLARATION}: "oui"` manque']


def test_un_balayage_n_est_joue_que_par_un_pas():
    ci = _job(_flux("ci.yml"), "Tests Python (pytest)")
    pg = _job(_flux("postgresql.yml"), "Suite pytest sur PostgreSQL")
    assert not fautes_balayages(ci), fautes_balayages(ci)
    assert not fautes_balayages(pg), fautes_balayages(pg)


def test_le_controle_des_balayages_refuse_les_trois_fautes():
    pas = {"run": f"bash {BALAYAGES}"}
    suite = {"run": f"bash ../{SCRIPT}"}
    declaree = {**suite, "env": {DECLARATION: "oui"}}
    assert fautes_balayages({"steps": [pas, suite]})  # joués deux fois (avant #3461)
    assert fautes_balayages({"steps": [declaree]})  # exclus et joués nulle part
    assert fautes_balayages({"steps": [declaree, pas]})  # joués APRÈS la suite
    assert not fautes_balayages({"steps": [pas, declaree]})
    assert not fautes_balayages({"steps": [suite]})


def test_le_marqueur_ne_depend_pas_de_l_environnement():
    """Le complément `-m "not balayage"` n'est exact que si le pas sans base et la suite
    avec base marquent les MÊMES tests : le détecteur ne lit que le fichier."""
    source = (Path(__file__).parent / "aides_balayages.py").read_text(encoding="utf-8")
    assert "environ" not in source and "getenv" not in source


def test_un_module_de_balayages_ne_remet_pas_la_base_a_neuf():
    from tests.aides_balayages import est_un_balayage
    from tests.aides_balayages import remise_a_neuf_requise

    ici = str(Path(__file__).resolve())
    avec_base = str(Path(__file__).with_name("test_ticket_confidentiel.py").resolve())
    assert est_un_balayage(ici) and not est_un_balayage(avec_base)  # cas zéro
    assert not remise_a_neuf_requise("schema", ici)
    assert remise_a_neuf_requise("schema", avec_base)
    assert not remise_a_neuf_requise(None, avec_base)  # sans base, rien à remettre

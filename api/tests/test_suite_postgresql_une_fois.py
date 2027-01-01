"""La suite pytest tourne sur PostgreSQL, UNE fois par événement de CI (#2004).

Deux checks REQUIS de `main` la portent, et aucun ne se renomme sans toucher la
protection de branche :

- « Tests Python (pytest) » (`ci.yml`) la juge pour les PR vers `dev` et le
  lancement à la main ;
- « Suite pytest sur PostgreSQL » (`postgresql.yml`) la juge pour ce qui vise
  `main` — PR et push.

Chacun est le verdict de ses tranches (#4063, 🔒 `test_tranches_pytest.py`) ; ce sont elles
qui jouent la suite.

La condition des tranches de `ci.yml` n'a de sens que contre les déclencheurs de
`postgresql.yml` : l'un change sans l'autre, et la suite tourne deux fois — ou,
pire, ne tourne plus pour `main` derrière un check vert.

Un balayage n'est joué que par un pas (#3461) : dans `ci.yml`, le pas « Balayages du
dépôt » (`balayages.sh`) du job des contrôles les joue, et la suite les exclut sur la
déclaration `BALAYAGES_DEJA_JOUES=oui` — que seul un job jugé par le même verdict que ce
pas peut faire.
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

NUIT = "github.event_name == 'schedule'"
CONDITION_LOT = "${{ !cancelled() && needs.lot.outputs['suite-pytest'] != 'oui' }}"


def _flux(nom: str) -> dict:
    return yaml.safe_load((WORKFLOWS / nom).read_text(encoding="utf-8"))


def _job(flux: dict, nom: str) -> dict:
    jobs = [j for j in flux["jobs"].values() if j.get("name") == nom]
    assert len(jobs) == 1, f"le job « {nom} » — check requis de main — a disparu ou est doublé"
    return jobs[0]


def _tranches(flux: dict, requis: str) -> dict:
    """Le job qui joue la suite, et que le job au nom requis juge."""
    verdict = _job(flux, requis)
    besoins = verdict["needs"] if isinstance(verdict["needs"], list) else [verdict["needs"]]
    joueurs = [flux["jobs"][b] for b in besoins if _joue(flux["jobs"][b], SCRIPT)]
    assert len(joueurs) == 1, f"« {requis} » doit juger un job qui lance {SCRIPT}, et un seul"
    return joueurs[0]


def _joue(job: dict, script: str) -> list[int]:
    return [i for i, e in enumerate(job.get("steps") or []) if script in str(e.get("run", ""))]


def _etape_suite(job: dict) -> dict:
    etapes = [e for e in job["steps"] if SCRIPT in str(e.get("run", ""))]
    assert len(etapes) == 1, f"{SCRIPT} doit être lancé par une étape et une seule"
    return etapes[0]


def test_postgresql_yml_joue_la_suite_pour_main_seulement():
    flux = _flux("postgresql.yml")
    on = declencheurs(flux)
    assert on["push"]["branches"] == ["main"]
    assert on["pull_request"]["branches"] == ["main"]
    job = _tranches(flux, "Suite pytest sur PostgreSQL")
    etape = _etape_suite(job)
    #  Une seule condition : le lot a déjà joué la suite sur cet arbre, à la version près
    #  (#4215, 🔒 `test_ci_arbre_du_lot.py`).
    assert "if" not in etape and job["if"] == CONDITION_LOT, (
        "la suite y tourne sans autre condition"
    )
    assert job["env"]["TESTS_BASE_URL"].startswith("postgresql+psycopg://")


def test_ci_yml_joue_la_suite_quand_postgresql_yml_ne_tourne_pas():
    flux = _flux("ci.yml")
    assert "dev" in declencheurs(flux)["pull_request"]["branches"]
    job = _tranches(flux, "Tests Python (pytest)")
    etape = _etape_suite(job)
    assert "if" not in etape and job["if"].endswith(f"&& ({CONDITION_CI})) }}}}"), (
        f"les tranches doivent tourner exactement quand postgresql.yml ne tourne pas : "
        f"`{CONDITION_CI}`"
    )
    #  Le verdict n'accepte leur saut que sur la MÊME condition.
    juge = _job(flux, "Tests Python (pytest)")["steps"][1]
    assert juge["with"]["due"] == f"${{{{ {NUIT} && 'nuit' || {CONDITION_CI} }}}}"
    #  Au niveau du job : le rejeu du poste ne lit que l'`env:` des étapes.
    assert job["env"]["TESTS_BASE_URL"].startswith("postgresql+psycopg://")
    assert "TESTS_BASE_URL" not in etape.get("env", {})
    assert "postgres" in job.get("services", {}), "la suite n'a pas de serveur PostgreSQL"


def fautes_balayages(suite: dict, juges_avec_elle: list[dict]) -> list[str]:
    """PURE. Un balayage est joué une fois : par la suite, ou par un job que le même
    verdict exige."""
    (rang,) = _joue(suite, SCRIPT)
    declare = (suite["steps"][rang].get("env") or {}).get(DECLARATION) == "oui"
    pas = [(j, i) for j in [suite, *juges_avec_elle] for i in _joue(j, BALAYAGES)]
    if not pas:
        return [f"{DECLARATION} sans pas `{BALAYAGES}` : aucun balayage joué"] if declare else []
    if len(pas) > 1 or "if" in pas[0][0]["steps"][pas[0][1]]:
        return [f"`{BALAYAGES}` doit tourner une fois, sans condition"]
    return [] if declare else [f'la suite rejoue les balayages : `{DECLARATION}: "oui"` manque']


def test_un_balayage_n_est_joue_que_par_un_pas():
    for fichier, requis in (
        ("ci.yml", "Tests Python (pytest)"),
        ("postgresql.yml", "Suite pytest sur PostgreSQL"),
    ):
        flux = _flux(fichier)
        suite, besoins = _tranches(flux, requis), _job(flux, requis)["needs"]
        autres = [flux["jobs"][b] for b in besoins if b in flux["jobs"]]
        fautes = fautes_balayages(suite, [j for j in autres if j is not suite])
        assert not fautes, f"{fichier} : {fautes}"


def test_le_controle_des_balayages_refuse_les_trois_fautes():
    pas = {"steps": [{"run": f"bash {BALAYAGES}"}]}
    suite = {"steps": [{"run": f"bash ../{SCRIPT}"}]}
    declaree = {"steps": [{**suite["steps"][0], "env": {DECLARATION: "oui"}}]}
    assert fautes_balayages(suite, [pas])  # joués deux fois (avant #3461)
    assert fautes_balayages(declaree, [])  # exclus et joués nulle part
    assert fautes_balayages(declaree, [{"steps": [{**pas["steps"][0], "if": "x"}]}])  # parfois
    assert not fautes_balayages(declaree, [pas])
    assert not fautes_balayages(suite, [])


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

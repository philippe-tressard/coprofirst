"""Chaque job d'un workflow de `main` ou planifié finit par l'alerte d'échec (#2988).

`standards/07` §1 bis : un rouge de la branche de production ou d'un passage
planifié ouvre (ou complète) un ticket, par un pas final `if: failure()`, et un
contrôle refuse un job ajouté qui ne l'a pas. La règle vit dans
`scripts/ci/signaler_echec_ci.py` (une fonction, jamais une copie par workflow) ;
ce test tient le BRANCHEMENT :

- la portée : tout workflow déclenché par un `push` sur `main` ou un `schedule`.
  Un workflow de PR seulement en est exclu, et c'est voulu : son rouge se voit sur
  la PR, là où l'on travaille ;
- chaque job de la portée : dernier pas `if: failure()` qui appelle l'action
  composite `.github/actions/alerte-echec` (l'avant-dernier devant la marque « arbre
  jugé vert ») — une seule écriture du pas, recopié seize fois jusqu'à #3471 ; le
  droit `issues: write` déclaré dans le job (les droits d'un workflow restent en
  lecture, `test_ci_installations_epinglees.py`) ; le script ET l'action présents sur
  le runner (un job sans extraction complète en fait une partielle qui les nomme, au
  même `if: failure()`) ;
- l'action elle-même lance le script avec `--signaler` et le jeton du passage, et
  elle est ESSAYÉE à chaque PR (où le script rend 0 sans rien ouvrir) : le chemin
  `failure()` ne s'exerce jamais dans une CI verte, l'essai prouve qu'il se résout.
"""

from __future__ import annotations

import pytest
import yaml

from tests.conftest import racine_depot

RACINE = racine_depot()
WORKFLOWS = RACINE / ".github" / "workflows"
SCRIPT = "scripts/ci/signaler_echec_ci.py"
ACTION = "./.github/actions/alerte-echec"
FICHIER_ACTION = RACINE / ACTION / "action.yml"


def _declencheurs(donnees: dict) -> dict:
    on = donnees.get("on", donnees.get(True)) or {}
    return on if isinstance(on, dict) else {cle: None for cle in on}


def dans_la_portee(donnees: dict) -> bool:
    on = _declencheurs(donnees)
    push = on.get("push") or {}
    return "schedule" in on or "main" in (push.get("branches") or [])


def fautes_du_job(donnees: dict, nom: str, job: dict) -> list[str]:
    fautes = []
    etapes = job.get("steps") or []
    #  La marque « arbre jugé vert » reste la dernière (`test_ci_arbre_deja_vert.py`) :
    #  elle ne se pose que sur un vert, l'alerte se place donc juste avant elle.
    if etapes and "arbre-vert-" in str((etapes[-1].get("with") or {}).get("name", "")):
        etapes = etapes[:-1]
    dernier = etapes[-1] if etapes else {}
    if "failure()" not in str(dernier.get("if", "")) or dernier.get("uses") != ACTION:
        fautes.append(f"{nom} : le dernier pas n'est pas l'alerte `if: failure()` ({ACTION})")
    droits = job.get("permissions") or {}
    if not (isinstance(droits, dict) and droits.get("issues") == "write"):
        fautes.append(f"{nom} : pas de `issues: write` effectif, le ticket ne s'ouvrirait pas")
    extractions = [e for e in etapes if "actions/checkout" in str(e.get("uses", ""))]
    if not extractions:
        fautes.append(f"{nom} : aucun `actions/checkout` — le script n'est pas sur le runner")
    elif all((e.get("with") or {}).get("sparse-checkout") for e in extractions):
        nommes = " ".join(str(e["with"]["sparse-checkout"]) for e in extractions).split()
        fautes += [
            f"{nom} : l'extraction partielle ne pose pas `{chemin}` sur le runner"
            for chemin in (SCRIPT, ACTION[2:])
            #  Le fichier lui-même, ou un dossier qui le contient (#4215).
            if not any(f"{chemin}/".startswith(f"{nomme.rstrip('/')}/") for nomme in nommes)
        ]
    return fautes


def _workflows() -> list:
    trouves = sorted(WORKFLOWS.glob("*.yml"))
    assert len(trouves) >= 8, "relevé des workflows vide : contrôle impossible"
    return trouves


def test_la_portee_comprend_main_et_les_passages_planifies():
    portee = {f.name for f in _workflows() if dans_la_portee(yaml.safe_load(f.read_text()))}
    assert {"ci.yml", "images.yml", "veille-securite.yml"} <= portee, portee  # cas zéro


def _portee() -> list:
    #  Pas de test SAUTÉ en CI (#2952) : seuls les workflows de la portée sont
    #  paramétrés ; ceux de PR seulement en sont exclus, et c'est voulu.
    return [f for f in _workflows() if dans_la_portee(yaml.safe_load(f.read_text()))]


@pytest.mark.parametrize("fichier", _portee(), ids=lambda f: f.name)
def test_chaque_job_de_la_portee_finit_par_l_alerte(fichier):
    donnees = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    fautes = [f for nom, job in donnees["jobs"].items() for f in fautes_du_job(donnees, nom, job)]
    assert not fautes, f"{fichier.name} :\n" + "\n".join(fautes)


def test_le_controle_refuse_un_job_sans_alerte():
    #  Le contrôle lui-même : la forme fautive d'avant le correctif.
    sans = {"permissions": {"contents": "read"}, "jobs": {}}
    job = {"steps": [{"uses": "actions/checkout@x"}, {"run": "echo"}]}
    assert len(fautes_du_job(sans, "j", job)) == 2
    avec = {
        "steps": [{"uses": "actions/checkout@x"}, {"if": "failure()", "uses": ACTION}],
        "permissions": {"issues": "write"},
    }
    assert not fautes_du_job(sans, "j", avec)
    #  #3471 — le pas recopié d'avant l'action composite ne compte plus.
    recopie = {"if": "failure()", "run": f"python3 {SCRIPT} --signaler"}
    assert fautes_du_job(sans, "j", {**avec, "steps": [avec["steps"][0], recopie]})
    #  Une extraction partielle qui oublie l'action laisse l'alerte introuvable.
    partielle = {
        "uses": "actions/checkout@x",
        "if": "failure()",
        "with": {"sparse-checkout": SCRIPT},
    }
    fautes = fautes_du_job(sans, "j", {**avec, "steps": [partielle, avec["steps"][1]]})
    assert fautes == [
        "j : l'extraction partielle ne pose pas `.github/actions/alerte-echec` sur le runner"
    ]
    #  Le dossier qui les contient les pose ; un dossier au nom voisin, non (#4215).
    for dossiers, manquants in (("scripts/ci\n.github/actions", 0), ("scripts/c\n.github/act", 2)):
        partielle["with"] = {"sparse-checkout": dossiers}
        fautes = fautes_du_job(sans, "j", {**avec, "steps": [partielle, avec["steps"][1]]})
        assert len(fautes) == manquants, fautes
    assert dans_la_portee({"on": {"schedule": [{"cron": "0 1 * * *"}]}})
    assert not dans_la_portee({"on": {"pull_request": {"branches": ["dev"]}}})


def test_l_action_lance_le_script_avec_le_jeton_du_passage():
    action = yaml.safe_load(FICHIER_ACTION.read_text(encoding="utf-8"))
    assert action["runs"]["using"] == "composite"
    (etape,) = action["runs"]["steps"]
    assert SCRIPT in etape["run"] and "--signaler" in etape["run"]
    assert etape["shell"] == "bash"  # obligatoire dans une action composite
    assert etape["env"]["GH_TOKEN"] == "${{ github.token }}"


def test_l_action_est_essayee_a_chaque_pr():
    """Le chemin `failure()` ne s'exerce que sur un rouge de `main` : sans cet essai,
    une action qui ne se résout plus ne se verrait qu'au premier rouge — muet."""
    donnees = yaml.safe_load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"))
    essais = [
        e
        for job in donnees["jobs"].values()
        for e in job.get("steps") or []
        if e.get("uses") == ACTION and e.get("if") == "github.event_name == 'pull_request'"
    ]
    assert len(essais) == 1, essais

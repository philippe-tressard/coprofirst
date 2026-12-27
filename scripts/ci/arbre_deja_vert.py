#!/usr/bin/env python3
"""Un arbre déjà jugé vert ne se rejoue pas (#2632, 11/11/2026).

POURQUOI — le même arbre était jugé trois fois par GitHub : sur la PR du lot vers
`dev`, sur la PR `dev → main` (le squash dans `dev` donne l'arbre que la PR du lot a
jugé, quand `dev` n'a pas bougé entre-temps), puis sur le `push` de `main`. Chaque
fois ~20 min. Le rejeu du poste applique déjà « même arbre = trace valable » (#2245) ;
la CI, non.

🔴 UN CHECK REQUIS QUI CONCLUT « SUCCÈS » SANS JOUER EST UNE PORTE DE LA PROTECTION DE
`main`. D'où la règle : rien de ce qu'une exécution DÉPOSE ne fait foi. Chaque job
requis de `ci.yml` dépose bien, à son succès, un artefact `arbre-vert-<job>-<arbre>` —
mais ce n'est qu'un INDEX, qui dit quelle exécution relire. La preuve vient de
l'exécution elle-même, relue par l'API ; un job n'est sauté que si TOUT ceci tient :

1. l'exécution est celle du MÊME fichier de workflow (`.github/workflows/ci.yml`), sur
   CE dépôt, et sa tête aussi (une PR d'une fourche joue le `ci.yml` de la fourche) ;
2. le job correspondant y a conclu `success` — réellement joué : un job SAUTÉ ne
   compte pas, une tranche de Playwright non plus, et « Tests Python » exige que son
   étape pytest ait tourné (elle ne tourne que vers `dev`) ;
3. l'arbre du commit de cette exécution, RECALCULÉ par l'API git (jamais lu dans
   l'artefact), est égal à `HEAD^{tree}` ;
4. pour une exécution de PR — qui a jugé le commit de FUSION, pas sa tête —, la base
   D'ALORS est un ancêtre de la tête : la fusion avait alors l'arbre de la tête. La
   base d'alors se lit dans le journal des mouvements de la branche (API `activity`),
   jamais dans `pull_requests[].base.sha` de l'exécution, qui donne la base ACTUELLE
   (constaté le 11/11 : trois exécutions d'avant la réécriture de `dev` y montraient
   toutes la pointe d'après). La fusion jugée (`GITHUB_SHA`) est fixée à l'ÉVÉNEMENT,
   qui précède la création de l'exécution : toute pointe de la base dans les
   `MARGE_BASE_S` secondes qui la précèdent doit être un ancêtre de la tête ; un
   mouvement postérieur ne la change plus (11/11 : `dev` a bougé 73 s après, et une
   marge symétrique refusait une preuve juste).
   La BRANCHE de base se lit dans `pull_requests` de l'exécution tant que la PR est
   ouverte ; après sa fusion — le push sur `main` —, ce champ est vide, et elle se lit
   dans les PR du commit de tête (`/commits/{sha}/pulls`, fermées comprises). Sans ce
   repli, le push de `main` ne sautait AUCUN job (0 sur 531 relevés, #3464).

La PR `dev → main` ne saute rien : le commit de version que `conduire-mep.sh` pose sur
`dev` (#2631) change l'arbre que la PR du lot avait jugé. Le push de `main` qui suit,
lui, porte l'arbre que la PR `dev → main` vient de juger.

Dans le doute — API muette, exécution introuvable, arbre différent, champ absent —, le
job JOUE, et le script dit pourquoi. Jamais un vert par absence de mesure
(`standards/04` §1).

POURQUOI DES ARTEFACTS COMME INDEX, ET PAS LE CACHE D'ACTIONS — le cache est cloisonné
par branche : la PR `dev → main` ne verrait jamais celui de la PR du lot. Les
artefacts se listent pour tout le dépôt.

HORS DE PORTÉE, par construction : seuls les jobs de `ci.yml` passent par ce juge. La
suite PostgreSQL (`postgresql.yml`) et CodeQL (`codeql-avant-dev.yml`) n'en dépendent
pas et jouent toujours. Pour `postgresql.yml`, c'est un choix, arbitré le 13/12/2026
(#3464) : 13 min de runner au push de `main`, mais la seule suite complète sur la base
avant la production — le choix prudent est qu'elle joue toujours, sans preuve à relire.
La nuit (`schedule`) n'est pas non plus un événement retenu : elle rejoue exprès un arbre
déjà jugé (#3454).

Usage : arbre_deja_vert.py chercher   (dans Actions : GITHUB_TOKEN, GITHUB_REPOSITORY,
                                       GITHUB_REPOSITORY_ID, ARBRE, JOBS, GITHUB_OUTPUT)
        arbre_deja_vert.py --selftest
Hors d'Actions (le rejeu du poste), `chercher` le dit et ne cherche rien.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
PREFIXE = "arbre-vert"
WORKFLOW = ".github/workflows/ci.yml"
EVENEMENTS = ("pull_request", "push", "workflow_dispatch")
#: Combien d'exécutions indexées relire au plus, par job.
CANDIDATS_MAX = 5
_SHA = re.compile(r"^[0-9a-f]{40}$")
#: La fusion d'une PR est fixée à l'événement, juste AVANT la création de l'exécution :
#: toute pointe de la base dans cette marge (secondes) doit être un ancêtre de la tête.
MARGE_BASE_S = 120

#: Le nom, dans l'exécution, de chaque job requis — confronté à `ci.yml` par
#: `test_ci_arbre_deja_vert.py`. `tranches` : le préfixe des variantes d'une matrice,
#: qui doivent TOUTES avoir réussi ; `etape_tranche` : l'étape que chacune doit avoir jouée.
JOBS_REQUIS: dict[str, dict[str, str]] = {
    "lint-backend": {"nom": "Lint Python (Ruff)"},
    "test-backend": {
        "nom": "Tests Python (pytest)",
        "tranches": "Suite pytest — tranche ",
        "etape_tranche": "Lancer pytest",
    },
    "test-scripts": {"nom": "Scripts d'infra (syntaxe + self-tests)"},
    "build-frontend": {"nom": "Build SvelteKit"},
    "e2e-frontend": {
        "nom": "Tests de navigateur (Playwright)",
        "tranches": "Tests de navigateur — ",
        #  #3454 : une tranche peut sauter ses tests et conclure `success` (la suite
        #  avancée sur une PR vers `dev`, `tranche-e2e.sh`) — chaque tranche doit avoir
        #  JOUÉ cette étape.
        "etape_tranche": "Tests de navigateur (la tranche, ou toute la suite sur le poste)",
    },
}


def nom_de_marque(job: str, arbre: str) -> str:
    """Le nom de l'artefact qui INDEXE l'exécution ayant jugé `arbre` pour `job`."""
    return f"{PREFIXE}-{job}-{arbre}"


def _reussi(jobs: list[dict], nom: str, etape: str | None) -> str | None:
    trouves = [j for j in jobs if j.get("name") == nom]
    if len(trouves) != 1:
        return f"job « {nom} » trouvé {len(trouves)} fois"
    if trouves[0].get("conclusion") != "success":
        return f"« {nom} » a conclu {trouves[0].get('conclusion')!r}, pas success"
    if etape:
        etapes = [e for e in trouves[0].get("steps") or [] if e.get("name") == etape]
        if len(etapes) != 1 or etapes[0].get("conclusion") != "success":
            return f"l'étape « {etape} » n'a pas tourné avec succès"
    return None


def _tranche_retenue(nom: str, regle: dict[str, str]) -> bool:
    """`seules` : les seules tranches qui portent ce mot ; `sauf` : toutes les autres."""
    if not nom.startswith(regle["tranches"]):
        return False
    if "seules" in regle:
        return regle["seules"] in nom
    return "sauf" not in regle or regle["sauf"] not in nom


def _secondes(horodatage: str) -> float | None:
    from datetime import datetime

    try:
        return datetime.fromisoformat(horodatage.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def bases_du_moment(activites: list[dict], instant: str, marge_s: int = MARGE_BASE_S):
    """Les pointes qu'a pu avoir la base pour une fusion fixée juste avant `instant`,
    ou None si on ne peut pas le dire. PURE. `activites` : le journal `activity`.

    La pointe d'avant la marge, puis chaque pointe posée dedans, jusqu'à `instant`
    compris ; ce qui suit ne change plus la fusion. Une branche
    supprimée dans la marge, un journal qui ne remonte pas jusqu'avant elle, un
    horodatage illisible : None — l'ancestralité n'est pas établie.
    """
    t = _secondes(instant)
    if t is None:
        return None
    datees = []
    for a in activites:
        s = _secondes(a.get("timestamp", ""))
        if s is None:
            return None
        datees.append((s, a.get("after", "")))
    datees.sort()
    avant = [apres for s, apres in datees if s <= t - marge_s]
    if not avant:
        return None
    pointes = [avant[-1]] + [apres for s, apres in datees if t - marge_s < s <= t]
    if any(not _SHA.match(x or "") or set(x) == {"0"} for x in pointes):
        return None
    return list(dict.fromkeys(pointes))


def juger(
    job: str,
    execution: dict,
    jobs: list[dict],
    arbre_execution: str | None,
    base_ancetre: bool | None,
    arbre: str,
    depot_id: int,
    regle: dict[str, str] | None = None,
) -> str | None:
    """Le motif pour lequel `execution` NE prouve PAS que `arbre` est vert pour `job`,
    ou None si elle le prouve. PURE : tout ce qu'elle lit lui est passé.

    `arbre_execution` : l'arbre du commit de tête, recalculé par l'API git.
    `base_ancetre` : pour une PR, la base enregistrée est-elle un ancêtre de la tête.
    `regle` : une règle qui n'exige qu'une PARTIE des tranches (`arbre_du_lot.py`).
    """
    regle = regle or JOBS_REQUIS.get(job)
    if regle is None:
        return f"job {job!r} inconnu du juge"
    if not _SHA.match(arbre or ""):
        return "arbre courant illisible"
    if execution.get("path") != WORKFLOW:
        return f"autre workflow ({execution.get('path')!r})"
    if (execution.get("repository") or {}).get("id") != depot_id:
        return "exécution d'un autre dépôt"
    if (execution.get("head_repository") or {}).get("id") != depot_id:
        return "tête venue d'un autre dépôt (fourche)"
    if execution.get("event") not in EVENEMENTS:
        return f"événement {execution.get('event')!r} non retenu"
    if execution.get("event") == "pull_request" and base_ancetre is None:
        return (
            "PR : base d'alors NON MESURÉE (branche ou journal illisible) — dans le doute, on joue"
        )
    if execution.get("event") == "pull_request" and base_ancetre is not True:
        return (
            "PR dont la base n'est pas un ancêtre de la tête : la fusion jugée avait un autre arbre"
        )
    if arbre_execution != arbre:
        return f"arbre différent ({(arbre_execution or 'illisible')[:12]})"
    motif = _reussi(jobs, regle["nom"], None)
    if motif:
        return motif
    if "tranches" in regle:
        tranches = [j for j in jobs if _tranche_retenue(j.get("name") or "", regle)]
        if not tranches:
            return "aucune tranche dans l'exécution"
        rouges = [j["name"] for j in tranches if j.get("conclusion") != "success"]
        if rouges:
            return f"tranche(s) non jouée(s) ou non verte(s) : {', '.join(rouges)}"
        etape = regle.get("etape_tranche")
        sans_tests = [j["name"] for j in tranches if etape and _reussi([j], j["name"], etape)]
        if sans_tests:
            return f"tranche(s) verte(s) sans tests joués : {', '.join(sans_tests)}"
    return None


# ── Entrées et sorties ──────────────────────────────────────────────────────────


def _lire(chemin: str, jeton: str) -> dict:
    requete = urllib.request.Request(
        f"{API}{chemin}",
        headers={
            "Authorization": f"Bearer {jeton}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(requete, timeout=20) as r:
        return json.load(r)


def _lire_liste(chemin: str, jeton: str) -> list[dict]:
    lu = _lire(chemin, jeton)
    if not isinstance(lu, list):
        raise TypeError(f"{chemin} : une liste attendue")
    return lu


def _toutes_les_pages(chemin: str, cle: str, jeton: str) -> list[dict]:
    elements: list[dict] = []
    for page in range(1, 6):
        lot = _lire(f"{chemin}&page={page}", jeton).get(cle, [])
        elements += lot
        if len(lot) < 100:
            return elements
    raise ValueError(f"{chemin} : plus de 500 éléments")


def _arbre_du_commit(depot: str, sha: str, jeton: str) -> str | None:
    if not _SHA.match(sha or ""):
        return None
    return (_lire(f"/repos/{depot}/git/commits/{sha}", jeton).get("tree") or {}).get("sha")


def base_de_la_pr(execution: dict, prs_du_commit: list[dict]) -> str | None:
    """La BRANCHE de base de la PR qu'`execution` a jugée, ou None. PURE.

    `pull_requests` de l'exécution tant que la PR est ouverte ; une fois fusionnée, ce
    champ est vide (#3464) et la base se lit dans les PR dont le commit de tête est
    celui de l'exécution (`prs_du_commit`). Deux bases possibles : inconnu.
    """
    prs = execution.get("pull_requests") or []
    if len(prs) == 1:
        return (prs[0].get("base") or {}).get("ref") or None
    if prs:
        return None
    tete = execution.get("head_sha")
    refs = {
        (p.get("base") or {}).get("ref")
        for p in prs_du_commit
        if (p.get("head") or {}).get("sha") == tete
    }
    return refs.pop() if len(refs) == 1 and None not in refs else None


def _base_ancetre(depot: str, execution: dict, jeton: str) -> bool | None:
    tete = execution.get("head_sha")
    prs_du_commit = (
        []
        if execution.get("pull_requests") or not _SHA.match(tete or "")
        else _lire_liste(f"/repos/{depot}/commits/{tete}/pulls?per_page=100", jeton)
    )
    #  La BRANCHE de base seulement : sa pointe d'alors se lit dans son journal.
    ref = base_de_la_pr(execution, prs_du_commit)
    if not ref or not _SHA.match(tete or ""):
        return None
    activites: list[dict] = []
    limite = (_secondes(execution.get("created_at", "")) or 0) - MARGE_BASE_S
    for page in range(1, 6):
        lot = _lire(f"/repos/{depot}/activity?ref=refs/heads/{ref}&per_page=100&page={page}", jeton)
        activites += lot
        if len(lot) < 100 or any((_secondes(a.get("timestamp", "")) or 0) <= limite for a in lot):
            break
    pointes = bases_du_moment(activites, execution.get("created_at", ""))
    if not pointes:
        return None
    for base in pointes:
        statut = _lire(f"/repos/{depot}/compare/{base}...{tete}", jeton).get("status")
        if statut not in ("ahead", "identical"):
            return False
    return True


def prouver(
    job: str,
    arbre: str,
    depot: str,
    depot_id: int,
    jeton: str,
    regle: dict[str, str] | None = None,
) -> tuple[int | None, str]:
    """(exécution qui prouve, ou None ; ce qui a été constaté)."""
    index = _lire(f"/repos/{depot}/actions/artifacts?name={nom_de_marque(job, arbre)}", jeton)
    candidats: list[int] = []
    for a in index.get("artifacts", []):
        identifiant = (a.get("workflow_run") or {}).get("id")
        if isinstance(identifiant, int) and identifiant not in candidats:
            candidats.append(identifiant)
    if not candidats:
        return None, "aucune exécution indexée pour cet arbre"
    motifs = []
    for identifiant in candidats[:CANDIDATS_MAX]:
        execution = _lire(f"/repos/{depot}/actions/runs/{identifiant}", jeton)
        jobs = _toutes_les_pages(
            f"/repos/{depot}/actions/runs/{identifiant}/jobs?per_page=100", "jobs", jeton
        )
        base = (
            _base_ancetre(depot, execution, jeton)
            if execution.get("event") == "pull_request"
            else None
        )
        arbre_exe = _arbre_du_commit(depot, execution.get("head_sha", ""), jeton)
        motif = juger(job, execution, jobs, arbre_exe, base, arbre, depot_id, regle)
        if motif is None:
            return identifiant, f"arbre déjà jugé vert par l'exécution {identifiant}"
        motifs.append(f"{identifiant} : {motif}")
    return None, "aucune preuve — " + " ; ".join(motifs)


def chercher() -> int:
    env = os.environ
    if env.get("GITHUB_ACTIONS") != "true":
        print("· Hors d'Actions : aucune exécution à relire, chaque job joue (le rejeu du poste).")
        return 0
    arbre = env.get("ARBRE", "")
    sorties, resume = [f"arbre={arbre}"], ["| Job | Verdict |", "|---|---|"]
    try:
        depot_id = int(env["GITHUB_REPOSITORY_ID"])
        depot, jeton = env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"]
    except (KeyError, ValueError) as e:
        depot_id, depot, jeton = None, "", ""
        print(f"? Contexte illisible ({e}) : chaque job joue.")
    for job in env.get("JOBS", "").split():
        execution, constat = None, "contexte illisible"
        if depot_id is not None:
            try:
                execution, constat = prouver(job, arbre, depot, depot_id, jeton)
            except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as e:
                constat = f"API illisible ({e})"
        verdict = "✓ sauté" if execution else "joue"
        print(f"{job} : {verdict} — {constat}")
        if execution:
            lien = f"https://github.com/{depot}/actions/runs/{execution}"
            constat = constat.replace(str(execution), f"[{execution}]({lien})")
        resume.append(f"| `{job}` | {verdict} — {constat} |")
        sorties.append(f"{job}={'oui' if execution else 'non'}")
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write("\n".join(sorties) + "\n")
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"### Arbre `{arbre[:12]}`\n\n" + "\n".join(resume) + "\n")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        from arbre_deja_vert_selftest import lancer

        sys.exit(lancer())
    if sys.argv[1:] == ["chercher"]:
        sys.exit(chercher())
    print(__doc__.split("Usage :")[1].strip(), file=sys.stderr)
    sys.exit(2)

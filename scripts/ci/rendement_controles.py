#!/usr/bin/env python3
"""Ce que chaque contrôle de la CI coûte, et ce qu'il a attrapé (28/12/2026).

POURQUOI — 227 contrôles comptés le 28/12/2026, 189 n'avaient jamais rien refusé. On
n'ajoutait que : rien ne disait lequel relire, lequel accélérer. Le tri de ce jour-là s'est
aussi trompé sur un NOM : `lint:ilots-clairs` paraissait décoratif et tenait une règle de
sécurité. D'où deux principes : ce contrôle PROPOSE, il ne retire rien ; et il ne dit
« silencieux » que de ce qu'il a pu mesurer.

CE QU'IL LIT, sur FENETRE_JOURS
- l'inventaire vivant : `ci.yml` (étapes, et listes `COMMANDES` de `lancer_en_parallele`,
  dont le « # ▸ titre » est aussi le nom de l'ancienne étape : l'historique reste attribuable) ;
- les rouges de GitHub : étape en échec et, dans une famille, commande nommée par l'annotation ;
- les rouges du POSTE (`rejeu-durees.log`, `controles-rouges.tsv`, dans le dossier git) :
  depuis que le rejeu précède l'envoi, l'essentiel s'attrape là, et GitHub ne le voit pas ;
- les durées des derniers jobs verts.

CE QU'IL PROPOSE — « relire » : silencieux, vieux d'ANCIENNETE_JOURS, ni protégé ni déjà
tranché (PAR_LOT au plus, les plus coûteux d'abord) ; « accélérer » : LENT_S secondes ou
plus ; « jouer plus tôt » : ROUGES_FREQUENTS rouges ou plus.

PROTÉGÉ, jamais proposé : tout ce qui n'est pas un `npm run lint:*` (données, licences,
secrets, infra), ce que cite la skill `security-audit`, ce dont le script parle de sécurité,
ce qui tient les contrôles eux-mêmes. NON MESURÉ, jamais « silencieux » : trop jeune, ou
membre d'une famille rouge dont la commande n'a pas été nommée.

TRANCHÉ — `rendement_decisions.json` : après relecture, `garder` avec son motif et sa date ;
vaut VALIDITE_JOURS, puis se repose. Une entrée dont le contrôle a disparu fait échouer.

Usage : rendement_controles.py               le rapport (au poste : avec ses rouges)
        rendement_controles.py --rapport     idem, puis l'issue unique (gh, `GH_TOKEN`)
        rendement_controles.py --selftest
Codes : 0 rapport rendu · 1 décision périmée ou mal écrite · 2 INCONNU
"""

from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from aides_autotest import attentes
from aides_github import RACINE, Inconnu, depot, issue_ouverte, lire

CI = ".github/workflows/ci.yml"
DECISIONS = Path(__file__).with_name("rendement_decisions.json")
FENETRE_JOURS = 120
#: Plus jeune, un contrôle n'est pas « silencieux ». L'historique git commence le 07/09/2026.
ANCIENNETE_JOURS = 90
VALIDITE_JOURS = 365
PAR_LOT = 10
LENT_S = 10.0
ROUGES_FREQUENTS = 3
VERTS_LUS = 5
#: Au-delà, GitHub tait des annotations d'une étape (dix au plus) : la famille est douteuse.
ANNOTATIONS_MAX = 10
#: Cas zéro : `ci.yml` portait plus de 280 contrôles le 28/12/2026.
PLANCHER_CONTROLES = 150
JOB_FRONT = "build-frontend"
JOBS = ("lint-backend", "test-backend", "test-scripts", JOB_FRONT)
#: Des étapes qui préparent ou rendent compte : elles ne vérifient rien.
PREPARATION = re.compile(r"^(Installer|Construire|Bibliothèques|Alerte|Marque|L'action d'alerte)")
#: La famille qui tient les contrôles eux-mêmes : silencieuse par nature.
FAMILLES_PROTEGEES = {"Les contrôles et les consignes se tiennent eux-mêmes"}
SENSIBLE = re.compile(
    r"\b(XSS|CSP|CVE|injection|vulnérabilités?|sécurité|secrets?|droits|téléversements?|données? personnelles?|licences?)\b",
    re.IGNORECASE,
)
TITRE_ISSUE = "Rendement des contrôles de CI : à relire"


# ── L'inventaire (pur : texte → contrôles) ──────────────────────────────────────


def lire_controles(texte: str) -> list[dict]:
    """Les contrôles de `ci.yml` : `{cle, titre, etape, job}`.

    `cle` est la commande dans une liste `COMMANDES`, le nom de l'étape ailleurs. Même
    lecture à la forme que `ci_extraire` : job à 2 espaces, étape à 6, corps au-delà de 8.
    """
    controles: list[dict] = []
    job = etape = titre = None
    liste = False
    for ligne in texte.splitlines():
        if m := re.match(r"  ([\w-]+):\s*$", ligne):
            job, etape, liste = m.group(1), None, False
        elif m := re.match(r"      - (?:name:\s*(.*))?", ligne):
            etape = (m.group(1) or "").strip().strip("\"'") or None
            liste = False
        if job not in JOBS or not etape or PREPARATION.match(etape):
            continue
        nu = ligne.strip()
        if liste:
            if nu == "COMMANDES":
                liste = False
            elif nu.startswith("# ▸ "):
                titre = nu[4:]
            elif nu and not nu.startswith("#"):
                controles.append({"cle": nu, "titre": titre or nu, "etape": etape, "job": job})
        elif nu.endswith("<<'COMMANDES'"):
            liste, titre = True, None
            #  L'étape devient une famille : ce sont ses commandes qui comptent.
            controles = [c for c in controles if c["cle"] != etape]
        elif re.match(r"        run:", ligne):
            controles.append({"cle": etape, "titre": etape, "etape": etape, "job": job})
    return controles


def commande_nommee(message: str) -> str | None:
    """La commande que `lancer_en_parallele` a nommée dans son annotation d'erreur."""
    m = re.match(r"échec \(code -?\d+\) : (.+)", message.strip())
    return m.group(1).strip() if m else None


# ── Les faits (purs) ────────────────────────────────────────────────────────────


def compter(controles: list[dict], echecs: list[tuple[str, list[str]]]) -> tuple[Counter, set, Counter]:
    """`(rouges par clé, clés douteuses, noms non attribués)`.

    `echecs` : `(étape en échec, commandes nommées)`. Un rouge de famille sans commande
    lisible ne blanchit personne : tous ses membres deviennent douteux.
    """
    cles = {c["cle"] for c in controles}
    par_nom, familles = defaultdict(set), defaultdict(set)
    for c in controles:
        par_nom[c["titre"]].add(c["cle"])
        if c["etape"] != c["cle"]:
            familles[c["etape"]].add(c["cle"])
    rouges, douteux, inconnus = Counter(), set(), Counter()
    for etape, commandes in echecs:
        for cle in commandes:
            if cle in cles:
                rouges[cle] += 1
            else:
                inconnus[cle] += 1
        if commandes and len(commandes) < ANNOTATIONS_MAX:
            continue
        if etape in familles:
            douteux |= familles[etape]
        elif etape in par_nom:
            rouges.update(par_nom[etape])
        elif not commandes and not PREPARATION.match(etape):
            inconnus[etape] += 1
    return rouges, douteux, inconnus


def juger(c: dict, faits: dict) -> str:
    """`rouge`, `protege`, `tranche`, `non_mesure` ou `silencieux`."""
    cle = c["cle"]
    if faits["rouges"].get(cle):
        return "rouge"
    if not cle.startswith("npm run lint:") or c["etape"] in FAMILLES_PROTEGEES:
        return "protege"
    if cle in faits["sensibles"]:
        return "protege"
    if cle in faits["tranches"]:
        return "tranche"
    if cle in faits["douteux"] or cle in faits["jeunes"]:
        return "non_mesure"
    return "silencieux"


def decisions_valides(decisions: dict, cles: set[str], jour: date) -> tuple[set[str], list[str]]:
    """`(clés tranchées et encore valables, fautes)`."""
    valables, fautes = set(), []
    for cle, d in decisions.items():
        try:
            le = date.fromisoformat(d["le"])
            bien = d["verdict"] == "garder" and bool(d["motif"].strip()) and le <= jour
        except (KeyError, TypeError, ValueError, AttributeError):
            bien = False
        if not bien:
            fautes.append(f"`{cle}` : verdict « garder », motif et date passée attendus")
        elif cle not in cles:
            fautes.append(f"`{cle}` : contrôle disparu de la CI — retirer la décision")
        elif jour - le <= timedelta(days=VALIDITE_JOURS):
            valables.add(cle)
    return valables, fautes


def proposer(controles: list[dict], faits: dict) -> dict[str, list[dict]]:
    duree = faits["durees"].get
    silencieux = [c for c in controles if juger(c, faits) == "silencieux"]
    silencieux.sort(key=lambda c: (-duree(c["cle"], 0.0), c["cle"]))
    lents = [c for c in controles if duree(c["cle"], 0.0) >= LENT_S]
    lents.sort(key=lambda c: -duree(c["cle"]))
    frequents = [c for c in controles if faits["rouges"].get(c["cle"], 0) >= ROUGES_FREQUENTS]
    frequents.sort(key=lambda c: -faits["rouges"][c["cle"]])
    return {"relire": silencieux[:PAR_LOT], "accelerer": lents, "plus_tot": frequents}


# ── Les lectures (effets de bord) ───────────────────────────────────────────────


def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(RACINE), *args], capture_output=True, text=True)
    if r.returncode:
        raise Inconnu(f"git {args[0]} : {r.stderr.strip()[:200]}")
    return r.stdout


def controles_jeunes(controles: list[dict], limite: date) -> set[str]:
    """Ceux que `ci.yml` ne portait pas encore à cette date."""
    commit = _git("rev-list", "-1", f"--before={limite.isoformat()} 00:00", "HEAD").strip()
    if not commit:
        raise Inconnu(f"aucun commit avant le {limite} : clone partiel ? (`fetch-depth: 0`)")
    alors = _git("show", f"{commit}:{CI}")
    return {
        c["cle"] for c in controles if not re.search(re.escape(c["cle"]) + r"(?![\w:-])", alors)
    }


def controles_sensibles(controles: list[dict]) -> set[str]:
    """Cités par la skill `security-audit`, ou dont le script parle lui-même de sécurité."""
    skill = RACINE / ".claude/skills/security-audit"
    textes = [p.read_text(encoding="utf-8") for p in skill.glob("*.md")]
    if not textes:
        raise Inconnu(f"skill de sécurité illisible : {skill}")
    cites = set(re.findall(r"\blint:[\w-]+", "\n".join(textes)))
    front = RACINE / "front"
    scripts = json.loads((front / "package.json").read_text(encoding="utf-8"))["scripts"]
    sensibles = set()
    for c in controles:
        noms = re.findall(r"npm run ([\w:.-]+)", c["cle"])
        fichiers = {f for n in noms for f in re.findall(r"scripts/[\w./-]+\.mjs", scripts.get(n, ""))}
        if cites & set(noms) or any(
            SENSIBLE.search((front / f).read_text(encoding="utf-8")) for f in fichiers
        ):
            sensibles.add(c["cle"])
    return sensibles


def _executions(nom: str, filtre: str, jeton: str, maximum: int) -> list[int]:
    ids: list[int] = []
    for page in range(1, 11):
        lot = lire(
            f"/repos/{nom}/actions/workflows/ci.yml/runs?{filtre}&per_page=100&page={page}", jeton
        )
        runs = (lot or {}).get("workflow_runs", [])
        ids += [r["id"] for r in runs]
        if len(runs) < 100 or len(ids) >= maximum:
            break
    return ids[:maximum]


def _jobs(nom: str, execution: int, jeton: str) -> list[dict]:
    reponse = lire(f"/repos/{nom}/actions/runs/{execution}/jobs?per_page=100", jeton)
    return (reponse or {}).get("jobs", [])


def echecs_github(controles: list[dict], jeton: str, debut: date) -> list[tuple[str, list[str]]]:
    nom = depot()
    familles = {c["etape"] for c in controles if c["etape"] != c["cle"]}
    ids = _executions(nom, f"status=failure&created=%3E={debut.isoformat()}", jeton, 1000)

    def d_une(execution: int) -> list[tuple[str, list[str]]]:
        trouves = []
        for job in _jobs(nom, execution, jeton):
            for etape in job.get("steps") or []:
                if etape.get("conclusion") != "failure":
                    continue
                commandes: list[str] = []
                if etape["name"] in familles:
                    notes = lire(f"/repos/{nom}/check-runs/{job['id']}/annotations", jeton)
                    commandes = [c for a in notes or [] if (c := commande_nommee(a.get("message") or ""))]
                trouves.append((etape["name"], commandes))
        return trouves

    with ThreadPoolExecutor(max_workers=8) as pool:
        return [e for lot in pool.map(d_une, ids) for e in lot]


def lire_journaux(controles: list[dict], durees: str, detail: str, debut: str) -> list[tuple[str, list[str]]]:
    """Les rouges du poste. PURE. Une famille rouge ne rend ses membres douteux que si le
    détail du même jour ne nomme aucune de ses commandes."""
    familles = {c["cle"]: c["etape"] for c in controles if c["etape"] != c["cle"]}
    echecs, nommees = [], set()
    for ligne in detail.splitlines():
        quand, _, commande = ligne.partition("\t")
        if quand >= debut and commande:
            echecs.append(("", [commande]))
            nommees.add((quand[:10], familles.get(commande)))
    for ligne in durees.splitlines():
        c = ligne.split("\t")
        if len(c) == 9 and c[7] == "FAIL" and c[0] >= debut and c[4] in JOBS:
            if (c[0][:10], c[5]) not in nommees:
                echecs.append((c[5], []))
    return echecs


def echecs_poste(controles: list[dict], debut: date) -> list[tuple[str, list[str]]] | None:
    """Les rouges du rejeu au poste ; None hors du poste (aucun journal)."""
    commun = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip())

    def texte(*noms: str) -> str:
        return "\n".join(
            (commun / n).read_text(encoding="utf-8", errors="replace")
            for n in noms if (commun / n).is_file()
        )

    durees, detail = texte("rejeu-durees.log.1", "rejeu-durees.log"), texte("controles-rouges.tsv")
    if not durees and not detail:
        return None
    return lire_journaux(controles, durees, detail, debut.isoformat())


def durees_vertes(controles: list[dict], jeton: str) -> dict[str, float]:
    """La médiane, en secondes, sur les derniers passages verts d'une PR."""
    from datetime import datetime

    nom = depot()
    par_nom = defaultdict(set)
    for c in controles:
        par_nom[c["titre"]].add(c["cle"])
    cles = {c["cle"] for c in controles}
    mesures: dict[str, list[float]] = defaultdict(list)
    for execution in _executions(nom, "status=success&event=pull_request", jeton, VERTS_LUS):
        for job in _jobs(nom, execution, jeton):
            if job.get("conclusion") != "success" or not job.get("steps"):
                continue
            for e in job["steps"]:
                if e["name"] in par_nom and e.get("started_at") and e.get("completed_at"):
                    t = [datetime.fromisoformat(e[k].replace("Z", "+00:00"))
                         for k in ("started_at", "completed_at")]
                    for cle in par_nom[e["name"]]:
                        mesures[cle].append((t[1] - t[0]).total_seconds())
            if job["name"] not in ("Build SvelteKit", "Scripts d'infra (syntaxe + self-tests)"):
                continue
            journal = subprocess.run(
                ["gh", "api", f"repos/{nom}/actions/jobs/{job['id']}/logs"],
                capture_output=True, text=True, errors="replace",
            )
            for s, cle in re.findall(r"\bOK +([\d.]+) s  (.+)", journal.stdout):
                if cle.strip() in cles:
                    mesures[cle.strip()].append(float(s))
    return {cle: statistics.median(v) for cle, v in mesures.items()}


# ── Le rapport ──────────────────────────────────────────────────────────────────


def corps_du_rapport(controles: list[dict], faits: dict, inconnus: Counter, poste: bool) -> str:
    verdicts = Counter(juger(c, faits) for c in controles)
    p = proposer(controles, faits)
    s = [
        (f"{len(controles)} contrôles sur {FENETRE_JOURS} jours : {verdicts['rouge']} ont attrapé "
        f"quelque chose, {verdicts['silencieux']} silencieux, {verdicts['protege']} protégés, "
        f"{verdicts['tranche']} déjà tranchés, {verdicts['non_mesure']} non mesurés "
        "(trop jeunes, ou rouge de famille non nommé)."),
        "" if poste else
        ("\n⚠️ Rouges de GitHub seuls. Avant toute décision, rejouer **au poste**, qui ajoute les "
        "siens :\n`GITHUB_TOKEN=$(gh auth token) python3 scripts/ci/rendement_controles.py`"),
    ]

    def table(titre: str, conseil: str, lignes: list[dict]) -> None:
        if not lignes:
            return
        s.extend(["", f"### {titre}", conseil, "", "| Contrôle | Commande | Durée | Rouges |",
                  "|---|---|---:|---:|"])
        for c in lignes:
            d = faits["durees"].get(c["cle"])
            duree = ("en famille" if c["etape"] != c["cle"] else "—") if d is None else f"{d:.1f} s".replace(".", ",")
            commande = "—" if c["cle"] == c["titre"] else f"`{c['cle']}`"
            s.append(f"| {c['titre']} | {commande} | {duree} | {faits['rouges'].get(c['cle'], 0)} |")

    table("À relire", "Lire le CODE et son ticket, jamais le nom seul : retirer, ou inscrire "
          "`garder` et son motif dans `scripts/ci/rendement_decisions.json`.", p["relire"])
    table("À accélérer", f"{LENT_S:g} s ou plus par passage.", p["accelerer"])
    table("À jouer plus tôt", f"{ROUGES_FREQUENTS} rouges ou plus : candidats au `pre-commit`, "
          "ou à rendre impossibles par construction.", p["plus_tot"])
    if inconnus:
        s += ["", "Rouges d'étapes que la CI ne porte plus sous ce nom : "
              + ", ".join(f"{n} ({k})" for n, k in inconnus.most_common(8)) + "."]
    s += ["", "Suite pytest et tests de navigateur : hors de cette mesure (une étape pour tous)."]
    return "\n".join(s)


def rapporter(corps: str, a_relire: bool) -> None:
    """Une seule issue, dont le CORPS est réécrit : un commentaire par mois serait du bruit."""
    issue = issue_ouverte(TITRE_ISSUE)
    if a_relire and issue is None:
        geste = ["create", "--title", TITRE_ISSUE, "--label", "enhancement", "--body", corps]
    elif a_relire:
        geste = ["edit", str(issue), "--body", corps]
    elif issue is not None:
        geste = ["close", str(issue), "--reason", "completed", "--comment", corps]
    else:
        return
    subprocess.run(["gh", "issue", *geste], check=True)


def principal(rapport: bool) -> int:
    jour = date.today()
    debut = jour - timedelta(days=FENETRE_JOURS)
    jeton = os.environ.get("GITHUB_TOKEN", "")
    try:
        if not jeton:
            raise Inconnu("GITHUB_TOKEN absent")
        controles = lire_controles((RACINE / CI).read_text(encoding="utf-8"))
        if len(controles) < PLANCHER_CONTROLES:
            raise Inconnu(f"{len(controles)} contrôle(s) lu(s), {PLANCHER_CONTROLES} attendus")
        decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
        tranches, fautes = decisions_valides(decisions, {c["cle"] for c in controles}, jour)
        poste = echecs_poste(controles, debut)
        rouges, douteux, inconnus = compter(
            controles, echecs_github(controles, jeton, debut) + (poste or [])
        )
        faits = {
            "rouges": rouges, "douteux": douteux, "tranches": tranches,
            "jeunes": controles_jeunes(controles, jour - timedelta(days=ANCIENNETE_JOURS)),
            "sensibles": controles_sensibles(controles),
            "durees": durees_vertes(controles, jeton),
        }
    except (Inconnu, OSError, json.JSONDecodeError) as e:
        print(f"INCONNU — {e}")
        return 2
    corps = corps_du_rapport(controles, faits, inconnus, poste is not None)
    print(corps)
    for f in fautes:
        print(f"::error::décision à corriger — {f}")
    if rapport:
        rapporter(corps + "\n\n— `scripts/ci/rendement_controles.py`",
                  bool(proposer(controles, faits)["relire"]))
    return 1 if fautes else 0


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments == ["--selftest"]:
        from rendement_controles_selftest import autotest

        sys.exit(autotest(attentes))
    if arguments not in ([], ["--rapport"]):
        print(__doc__.split("Usage :")[1].split("Codes")[0].strip(), file=sys.stderr)
        sys.exit(64)
    sys.exit(principal(rapport=arguments == ["--rapport"]))

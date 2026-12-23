#!/usr/bin/env python3
"""Le CORRECTEUR des signalements — palier 2 du robot (spec `remontee-bugs.md` §5, #3735),
lancé par le workflow du dépôt PRIVÉ (source : `infra/signalements/tri-signalements.yml`).

    python scripts/corriger_signalement.py choisir   --travail DIR [--numero N]
    python scripts/corriger_signalement.py corriger  --travail DIR --clone DIR
    python scripts/corriger_signalement.py eprouver  --travail DIR --clone DIR
    python scripts/corriger_signalement.py relire    --travail DIR --clone DIR
    python scripts/corriger_signalement.py proposer  --travail DIR --clone DIR [--ecrire]

Chaque geste est un job du workflow, avec ses seuls secrets ; ils se passent leurs
fichiers par `DIR` (artefacts) :

- `choisir` (jeton de l'App, lecture du dépôt privé) écrit `ticket.json` : le premier bug
  réel qui attend son passage (`correctif.a_corriger`) ;
- `corriger` (clé Anthropic seule) : le correcteur écrit dans une COPIE du clone sans `.git`,
  le diff se calcule en Python (`correctif.diff_fichier`) — jamais par `git` dans un arbre
  où l'agent a pu écrire une configuration qui exécuterait une commande ;
- `eprouver` (AUCUN secret) joue le test avant et après : c'est du code écrit par un agent ;
- `relire` (clé Anthropic seule) : le relecteur ne reçoit que le diff, jamais `ticket.json` ;
- `proposer` (jetons de l'App) décide (`correctif.decider`), puis, avec `--ecrire`, pousse la
  branche, ouvre la PR vers `dev` et rend compte au ticket. Il ne fusionne jamais.

Le journal ne porte que des numéros, des classes et des phrases fixes du robot.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import trier_signalement as robot  # noqa: E402
from app.utils.remontees_bug import contrat, tri  # noqa: E402
from app.utils.remontees_bug import correctif as cf  # noqa: E402
from app.utils.remontees_bug.github import API, ENTETES  # noqa: E402

CONSIGNES = robot.CONSIGNE.parent
#: Le dépôt public du logiciel, où part la PR — vers `dev`, jamais `main`.
LOGICIEL = "philippe-tressard/coprofirst"
BASE_PR = "dev"
#: Le délai de pytest, avant puis après : la preuve d'un seul module de tests.
DELAI_TESTS_S = 900

#: Le correcteur écrit dans son arbre, et là seulement ; le relecteur ne fait que lire.
CORRECTEUR = robot.Agent(
    CONSIGNES / "consigne-correcteur.md",
    cf.Correctif,
    tri.schema_ferme(cf.Correctif),
    outils=cf.OUTILS_CORRECTEUR,
    autorises=("Read", "Grep", "Glob", "Edit(./**)", "Write(./**)"),
    budget="5",
)
RELECTEUR = robot.Agent(
    CONSIGNES / "consigne-relecteur.md",
    cf.Relecture,
    tri.schema_ferme(cf.Relecture),
    outils=cf.OUTILS_RELECTEUR,
    autorises=cf.OUTILS_RELECTEUR,
)


# ── Fichiers de travail ─────────────────────────────────────────────────────


def ecrire(dossier: Path, nom: str, contenu) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    texte = contenu if isinstance(contenu, str) else json.dumps(contenu, ensure_ascii=False)
    (dossier / nom).write_text(texte, encoding="utf-8")


def lire(dossier: Path, nom: str, defaut=None):
    chemin = dossier / nom
    if not chemin.exists():
        return defaut
    texte = chemin.read_text(encoding="utf-8")
    return texte if nom.endswith(".patch") else json.loads(texte)


def modele_lu(dossier: Path, nom: str, modele) -> Optional[object]:
    brut = lire(dossier, nom)
    return modele.model_validate(brut) if brut else None


def sortie_github(cle: str, valeur: str) -> None:
    """Une sortie de l'étape (`$GITHUB_OUTPUT`), pour que les jobs suivants sachent s'ils
    ont un ticket : un numéro, jamais un texte."""
    if chemin := os.environ.get("GITHUB_OUTPUT"):
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(f"{cle}={valeur}\n")


# ── Le diff, calculé sans git dans l'arbre de l'agent ───────────────────────


def fichiers_de(racine: Path) -> dict[str, bytes]:
    """Les fichiers d'un arbre, hors `correctif.IGNORES` et hors liens symboliques."""
    lus = {}
    for dossier, sous, noms in os.walk(racine):
        sous[:] = [d for d in sous if d not in cf.IGNORES]
        for nom in noms:
            chemin = Path(dossier) / nom
            if not chemin.is_symlink():
                lus[chemin.relative_to(racine).as_posix()] = chemin.read_bytes()
    return lus


def patch_entre(avant: Path, apres: Path) -> str:
    a, b = fichiers_de(avant), fichiers_de(apres)
    morceaux = []
    for chemin in sorted(a.keys() | b.keys()):
        if a.get(chemin) == b.get(chemin):
            continue
        try:
            textes = [
                None if x is None else x.decode("utf-8") for x in (a.get(chemin), b.get(chemin))
            ]
        except UnicodeDecodeError:
            morceaux.append(cf.diff_binaire(chemin))
            continue
        morceaux.append(cf.diff_fichier(chemin, *textes))
    return "".join(morceaux)


def git(clone: Path, *args: str, verifier: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(clone), *args], capture_output=True, text=True, check=verifier
    )


# ── Les gestes ──────────────────────────────────────────────────────────────


def texte_du_signalement(ticket: dict, commentaires: list[tri.Ecrit]) -> str:
    """Ce qu'a écrit l'utilisateur : titre, ticket et réponses relayées — les mots que le
    diff ne doit pas recopier (`correctif.contenu_suspect`)."""
    reponses = [
        c.corps
        for c in commentaires
        if c.auteur == contrat.APP_DES_NOEUDS and c.corps.startswith(contrat.ENTETE_REPONSE)
    ]
    return "\n".join([str(ticket.get("title") or ""), str(ticket.get("body") or ""), *reponses])


def choisir(travail: Path, numero_demande: Optional[int]) -> None:
    depot = robot.Depot(os.environ["DEPOT"], os.environ["GH_TOKEN"])
    ouverts = depot.ouverts()
    for numero in [numero_demande] if numero_demande else sorted(ouverts):
        ticket = ouverts.get(numero)
        if ticket is None or not cf.a_corriger(robot.etiquettes(ticket)):
            continue
        commentaires = depot.commentaires(numero)
        auteur = str((ticket.get("user") or {}).get("login") or "")
        donnees = tri.donnees_pour_l_agent(
            str(ticket["title"]), tri.Ecrit(auteur=auteur, corps=ticket["body"] or ""), commentaires
        )
        signalement = texte_du_signalement(ticket, commentaires)
        ecrire(
            travail,
            "ticket.json",
            {"numero": numero, "donnees": donnees, "signalement": signalement},
        )
        sortie_github("numero", str(numero))
        print(f"#{numero} : à corriger")
        return
    print("Aucun bug réel n’attend son correctif.")


def corriger(travail: Path, clone: Path) -> None:
    ticket = lire(travail, "ticket.json")
    arbre = travail.parent / "arbre-du-correcteur"
    shutil.rmtree(arbre, ignore_errors=True)
    shutil.copytree(clone, arbre, ignore=shutil.ignore_patterns(*cf.IGNORES))
    modele = os.environ.get("TRI_MODELE") or "sonnet"
    issue, verdict, bilan = robot.juger(ticket["donnees"], str(arbre), modele, CORRECTEUR)
    print(f"#{ticket['numero']} : correcteur — {bilan}")
    patch = patch_entre(clone, arbre) if issue == tri.RECU else ""
    base = git(clone, "rev-parse", "HEAD").stdout.strip()
    ecrire(
        travail,
        "correctif.json",
        {"issue": issue, "base": base, "correctif": verdict.model_dump() if verdict else None},
    )
    ecrire(travail, "correctif.patch", patch)
    fichiers = cf.fichiers_du_patch(patch)
    print(f"#{ticket['numero']} : {verdict.cas if verdict else issue} — {len(fichiers)} fichier(s)")


def _pytest(api: Path, tests: list[str]) -> int:
    chemins = [str(Path(t).relative_to("api")) for t in tests]
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *chemins],
            cwd=api,
            capture_output=True,
            text=True,
            timeout=DELAI_TESTS_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return -1
    return r.returncode


def eprouver(travail: Path, clone: Path) -> None:
    """Le test seul sur le code d'avant, puis le correctif entier. Aucun secret ici."""
    lu = lire(travail, "correctif.json", {})
    correctif = cf.Correctif.model_validate(lu["correctif"]) if lu.get("correctif") else None
    patch = lire(travail, "correctif.patch", "")
    fichiers = cf.fichiers_du_patch(patch)
    if correctif is None or correctif.cas != "corrige" or cf.classer(fichiers)[0] == cf.SENSIBLE:
        print("Rien à éprouver : pas de correctif, ou correctif sensible.")
        return
    fichier = (travail / "correctif.patch").resolve()
    if git(clone, "apply", "--check", str(fichier), verifier=False).returncode:
        print("Le diff ne s’applique pas : rien n’est éprouvé.")
        return
    inclus = [f"--include={t}" for t in correctif.tests]
    git(clone, "apply", *inclus, str(fichier))
    avant = _pytest(clone / "api", correctif.tests)
    git(clone, "apply", "-R", *inclus, str(fichier))
    git(clone, "apply", str(fichier))
    apres = _pytest(clone / "api", correctif.tests)
    ecrire(travail, "epreuve.json", cf.Epreuve(avant=avant, apres=apres).model_dump())
    print(f"Épreuve : pytest rend {avant} avant, {apres} après.")


def relire(travail: Path, clone: Path) -> None:
    """Le relecteur ne reçoit que le diff et l'épreuve : jamais `ticket.json`."""
    patch = lire(travail, "correctif.patch", "")
    epreuve = modele_lu(travail, "epreuve.json", cf.Epreuve)
    if not patch or epreuve is None:
        print("Rien à relire.")
        return
    git(clone, "apply", str((travail / "correctif.patch").resolve()))
    donnees = "\n".join(
        [
            f"Épreuve du robot : pytest rend {epreuve.avant} avant le correctif, {epreuve.apres} après.",
            "",
            "# Diff à relire",
            "",
            *contrat.en_bloc(patch),
        ]
    )
    issue, verdict, bilan = robot.juger(
        donnees, str(clone), os.environ.get("TRI_MODELE") or "sonnet", RELECTEUR
    )
    print(f"Relecteur — {bilan}")
    ecrire(
        travail,
        "relecture.json",
        {"issue": issue, "relecture": verdict.model_dump() if verdict else None},
    )
    print(f"Relecture : {verdict.avis if verdict else issue}")


class Logiciel:
    """Le dépôt public, sous le jeton de l'App borné à lui (contenus et PR)."""

    def __init__(self, jeton: str) -> None:
        self.jeton = jeton
        self.base = f"{API}/repos/{LOGICIEL}"
        self.c = httpx.Client(headers={**ENTETES, "Authorization": f"Bearer {jeton}"}, timeout=30)

    def branche_existe(self, nom: str) -> bool:
        r = self.c.get(f"{self.base}/branches/{quote(nom, safe='')}")
        if r.status_code not in (200, 404):
            r.raise_for_status()
        return r.status_code == 200

    def identite(self) -> tuple[str, str]:
        r = self.c.get(f"{API}/users/{quote(contrat.ROBOT_DE_TRI)}")
        r.raise_for_status()
        return (
            contrat.ROBOT_DE_TRI,
            f"{r.json()['id']}+{contrat.ROBOT_DE_TRI}@users.noreply.github.com",
        )

    def pousser(self, clone: Path, numero: int, patch: Path) -> None:
        nom, courriel = self.identite()
        git(clone, "apply", "--index", str(patch))
        git(
            clone,
            "-c",
            f"user.name={nom}",
            "-c",
            f"user.email={courriel}",
            "commit",
            "-q",
            "-m",
            cf.message_commit(numero),
        )
        adresse = f"https://x-access-token:{self.jeton}@github.com/{LOGICIEL}.git"
        git(clone, "push", "-q", adresse, f"HEAD:refs/heads/{cf.branche(numero)}")

    def ouvrir_pr(self, numero: int, corps: str) -> str:
        pr = {
            "title": cf.titre_pr(numero),
            "head": cf.branche(numero),
            "base": BASE_PR,
            "body": corps,
        }
        r = self.c.post(f"{self.base}/pulls", json=pr)
        r.raise_for_status()
        return str(r.json()["html_url"])


def proposer(travail: Path, clone: Path, ecrire_: bool) -> int:
    """La décision, puis, avec `ecrire_`, la PR et le compte rendu. Un agent INDISPONIBLE
    (clé refusée, API en panne) ne consomme pas le ticket : rien n'est écrit, et le job
    échoue, ce qui avertit l'éditeur par GitHub — comme au tri."""
    ticket = lire(travail, "ticket.json")
    lu = lire(travail, "correctif.json", {})
    lue = lire(travail, "relecture.json", {})
    numero = int(ticket["numero"])
    if tri.INDISPONIBLE in (lu.get("issue"), lue.get("issue")):
        print(f"#{numero} : agent indisponible — rien n’est touché")
        return 1
    correctif = cf.Correctif.model_validate(lu["correctif"]) if lu.get("correctif") else None
    fichiers = cf.fichiers_du_patch(lire(travail, "correctif.patch", ""))
    epreuve = modele_lu(travail, "epreuve.json", cf.Epreuve)
    relecture = cf.Relecture.model_validate(lue["relecture"]) if lue.get("relecture") else None

    def connu(mot: str) -> bool:
        return (
            git(
                clone, "grep", "-q", "-i", "-w", "-F", "-e", mot, "--", ".", verifier=False
            ).returncode
            == 0
        )

    suspects = cf.contenu_suspect(fichiers, ticket["signalement"], connu)
    decision = cf.decider(correctif, fichiers, epreuve, relecture, suspects)
    logiciel = Logiciel(os.environ["GH_TOKEN_LOGICIEL"]) if ecrire_ else None
    if decision.proposer and logiciel and logiciel.branche_existe(cf.branche(numero)):
        decision = cf.Decision(
            proposer=False, classe=decision.classe, raisons=["branche déjà présente"]
        )
    print(
        f"#{numero} : {decision.etiquette} — {decision.classe or '-'} ; {' ; '.join(decision.raisons)}"
    )
    if not ecrire_:
        print("À blanc : rien n’est poussé ni écrit.")
        return 0
    adresse = ""
    if decision.proposer:
        logiciel.pousser(clone, numero, (travail / "correctif.patch").resolve())
        adresse = logiciel.ouvrir_pr(numero, cf.corps_pr(numero, decision, epreuve))
        print(f"#{numero} : PR ouverte vers {BASE_PR}")
    plan = tri.Plan(
        commentaires=[cf.commentaire_correctif(correctif, relecture, decision, adresse)],
        poser=(decision.etiquette,),
        retirer=(),
    )
    robot.Depot(os.environ["DEPOT"], os.environ["GH_TOKEN"]).jouer(numero, plan)
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("geste", choices=("choisir", "corriger", "eprouver", "relire", "proposer"))
    p.add_argument("--travail", type=Path, required=True)
    p.add_argument("--clone", type=Path)
    p.add_argument("--numero", type=int)
    p.add_argument("--ecrire", action="store_true")
    a = p.parse_args()
    if a.geste == "choisir":
        choisir(a.travail, a.numero)
    elif a.geste == "corriger":
        corriger(a.travail, a.clone)
    elif a.geste == "eprouver":
        eprouver(a.travail, a.clone)
    elif a.geste == "relire":
        relire(a.travail, a.clone)
    else:
        return proposer(a.travail, a.clone, a.ecrire)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Un rouge de `main` ou d'un passage planifié ouvre (ou complète) un ticket (#2988).

POURQUOI — `standards/07` §1 bis : un rouge de la branche de production ou d'un
passage planifié doit laisser une trace qu'on ne peut pas manquer. Le courriel de
GitHub sur un workflow planifié ne part pas toujours, ou ne se lit pas ; un ticket,
lui, compte parmi les issues ouvertes que chaque session trie. Ici, seule la veille
de sécurité ouvrait un ticket, et pour ses constats, pas pour sa propre panne ;
aucun `ci.yml` n'alertait sur un rouge de `main`. Instanciation éprouvée :
`scripts/signaler-echec-ci.py` du dépôt du site, adaptée.

QUAND : un passage planifié, ou un push / un lancement à la main sur `main`. Jamais
sur une PR ni une autre branche : son auteur voit le rouge là où il travaille. Hors
de GitHub Actions (le rejeu du poste, qui ne lit pas les `if:`), rien : code 0.

DÉDOUBLONNAGE : un ticket ouvert par workflow, reconnu à son titre exact ; un échec
suivant y ajoute un commentaire. Le ticket se ferme à la main, avec le passage revenu
au vert qui le prouve.

LE SILENCE vaut DELAI_HEURES pour une CAUSE (`standards/07` §3, coprofirst-ios#841) : le
job et chaque test tombé, ou le job et son étape quand aucun test ne l'est. Chaque
écriture porte la marque de ses causes ; seules comptent celles du robot des Actions,
jamais un commentaire d'une personne ni la date du ticket. Une cause neuve, ou illisible,
s'écrit tout de suite. Même règle, même marque que `signaler-echec-ci.py` du site ; seule
la lecture de ce qui est tombé diffère. Les tests tombés : TESTS_TOMBES, dans RUNNER_TEMP, rangés par
`--retenir` (pytest) et `front/e2e/rapport-tests-tombes.ts` ; l'étape : l'API des Actions.

LA COURSE (#3665, 16/12/2026) : chaque job appelle ce pas, et deux jambes d'une
matrice qui échouent ensemble lisent toutes deux « aucun ticket » avant que l'une
ait créé le sien — #3654 et #3655, à une seconde d'écart. Après une création, la
liste est donc RELUE : le plus ancien ticket du titre est gardé, les autres sont
fermés en doublon. Celui des deux qui relit en dernier voit forcément les deux ; le job
dont le ticket se ferme reporte sa cause sur le ticket gardé.

    python3 scripts/ci/signaler_echec_ci.py --signaler    # pas final `if: failure()`
    python3 scripts/ci/signaler_echec_ci.py --retenir < bilan-pytest.txt
    python3 scripts/ci/signaler_echec_ci.py --selftest

🔒 `api/tests/test_alerte_echec_ci.py` : chaque job d'un workflow de `main` ou
planifié finit par ce pas, avec le droit `issues: write`.
🔒 `api/tests/test_alerte_ci_causes.py` : le silence par cause.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = "scripts/ci/signaler_echec_ci.py"
ETIQUETTES = ("bug", "priorité haute")
DELAI_HEURES = 12
PRODUCTION = "refs/heads/main"
ATTENTE_RELECTURE_S = 5  # laisse au job concurrent le temps de créer le sien
TESTS_TOMBES = "tests-tombes.txt"  # dans RUNNER_TEMP, un test par ligne
ROBOT = "github-actions[bot]"  # l'auteur de ce que ce script écrit, et lui seul
CAUSES_CITEES = 20
TESTS_MAX = 200  # au-delà, la cause est l'étape : la marque dépasserait un corps GitHub
#  Un nom de test, jamais un journal capturé (« ERROR    module:fichier.py:12 … »).
_TOMBE = re.compile(r"^(?:FAILED|ERROR) (\S+\.py(?:::.+?)?)(?: - .*)?$", re.MULTILINE)


def titre(workflow: str) -> str:
    return f"CI rouge : {workflow}"


def concerne(env: dict) -> tuple[bool, str]:
    """PURE. Ce passage doit-il alerter ? (oui, raison)."""
    if env.get("GITHUB_ACTIONS") != "true":
        return False, "hors de GitHub Actions"
    evenement, ref = env.get("GITHUB_EVENT_NAME", ""), env.get("GITHUB_REF", "")
    if evenement == "schedule":
        return True, "passage planifié"
    if evenement in ("push", "workflow_dispatch") and ref == PRODUCTION:
        return True, f"{evenement} sur main"
    return (
        False,
        f"{evenement or '?'} sur {ref or '?'} : le rouge se voit là où l'on travaille",
    )


def marque(cause: str) -> str:
    """Ce qui fait reconnaître une cause dans une écriture : une empreinte, qu'aucun
    texte de la cause ne peut casser."""
    return f"<!-- alerte-ci {hashlib.sha256(cause.encode()).hexdigest()[:16]} -->"


def tues(causes: list[str], ecrits: list[dict], maintenant: datetime) -> list[str]:
    """PURE. Les causes que l'alerte a écrites depuis moins de DELAI_HEURES. Le dépôt est
    public : une marque recopiée par quelqu'un d'autre ne tait rien."""
    recents = ""
    for ecrit in ecrits:
        le = datetime.fromisoformat(ecrit["created_at"].replace("Z", "+00:00"))
        du_robot = (ecrit.get("user") or {}).get("login") == ROBOT
        if du_robot and maintenant - le < timedelta(hours=DELAI_HEURES):
            recents += ecrit.get("body") or ""
    return [c for c in causes if marque(c) in recents]


def a_ecrire(causes: list[str], ecrits: list[dict], maintenant: datetime) -> bool:
    """PURE. Une cause neuve parmi celles de ce rouge, ou aucune cause lisible."""
    return not causes or tues(causes, ecrits, maintenant) != causes


def tests_tombes(env: dict) -> list[str]:
    fichier = Path(env.get("RUNNER_TEMP") or os.devnull) / TESTS_TOMBES
    if not fichier.is_file():
        return []
    lignes = fichier.read_text(encoding="utf-8", errors="replace").splitlines()
    noms = sorted({ligne.strip() for ligne in lignes if ligne.strip()})
    return noms if len(noms) <= TESTS_MAX else []


def retenir(bilan: str, env: dict) -> None:
    """Range les tests tombés d'un bilan pytest (`-rfE`) là où l'alerte les lira."""
    noms = _TOMBE.findall(bilan)
    if noms and env.get("RUNNER_TEMP"):
        with open(
            Path(env["RUNNER_TEMP"]) / TESTS_TOMBES, "a", encoding="utf-8"
        ) as sortie:
            sortie.write("".join(f"{nom}\n" for nom in noms))


def _etapes(env: dict, gh) -> list[dict]:
    """Les étapes de CE job, reconnu à son runner (`GITHUB_JOB` ne dit pas la jambe d'une
    matrice). Sans droit `actions` : l'API des Actions d'un dépôt public se lit sans lui."""
    passage = (
        f"{env.get('GITHUB_RUN_ID')}/attempts/{env.get('GITHUB_RUN_ATTEMPT') or 1}"
    )
    chemin = f"repos/{env['GITHUB_REPOSITORY']}/actions/runs/{passage}/jobs"
    lus = json.loads(gh(["api", f"{chemin}?per_page=100"]))
    miens = [
        j for j in lus["jobs"] if j.get("runner_name") == env.get("RUNNER_NAME", "?")
    ]
    return (miens[-1].get("steps") or []) if miens else []


def causes_du_rouge(env: dict, gh, dormir) -> list[str]:
    """« job / test », ou « job / étape » ; vide = illisible, et l'alerte parle."""
    noms = tests_tombes(env)
    for essai in range(3 if not noms else 0):  # l'état d'une étape arrive avec retard
        try:
            noms = [
                e["name"]
                for e in _etapes(env, gh)
                if e.get("conclusion") in ("failure", "timed_out")
            ]
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
            print(f"::warning::signaler_echec_ci : étapes du job illisibles ({e})")
        if noms:
            break
        if essai < 2:
            dormir(ATTENTE_RELECTURE_S)
    return [f"{env.get('GITHUB_JOB', '?')} / {nom}" for nom in noms]


def doublons(workflow: str, ouverts: list[dict]) -> tuple[int | None, list[int]]:
    """PURE. (ticket gardé, tickets à fermer) parmi les ouverts du titre : le plus ancien reste."""
    numeros = sorted(t["number"] for t in ouverts if t.get("title") == titre(workflow))
    return (numeros[0], numeros[1:]) if numeros else (None, [])


def _lister(gh, depot: str) -> list[dict]:
    demande = "issue list --state open --limit 200 --json number,title -R".split()
    return json.loads(gh([*demande, depot]))


def _ecrits(gh, depot: str, numero: int) -> list[dict]:
    """Le ticket et ses commentaires. Illisibles : rien n'est réputé déjà signalé."""
    ticket = f"repos/{depot}/issues/{numero}"
    try:
        pages = json.loads(
            gh(["api", "--paginate", "--slurp", f"{ticket}/comments?per_page=100"])
        )
        return [json.loads(gh(["api", ticket])), *(c for page in pages for c in page)]
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f"::warning::signaler_echec_ci : #{numero} illisible ({e})")
        return []


def _completer(gh, env: dict, numero: int, causes: list[str], maintenant) -> None:
    """Le commentaire au ticket ouvert, sauf si l'alerte y a déjà dit chaque cause."""
    depot = env["GITHUB_REPOSITORY"]
    if a_ecrire(causes, _ecrits(gh, depot, numero), maintenant):
        gh(["issue", "comment", str(numero), "-R", depot, "--body", corps(env, causes)])
        print(f"signaler_echec_ci : commentaire ajouté au ticket #{numero}")
    else:
        print(
            f"signaler_echec_ci : même cause déjà signalée au ticket #{numero} "
            f"il y a moins de {DELAI_HEURES} h"
        )


def _fermer_doublons(
    gh, depot: str, workflow: str, dormir
) -> tuple[int | None, list[int]]:
    """Après une création : relire, garder le plus ancien, fermer les autres (#3665).
    Une relecture en panne ne défait rien : le ticket créé reste, l'alerte a eu lieu."""
    dormir(ATTENTE_RELECTURE_S)
    try:
        garde, a_fermer = doublons(workflow, _lister(gh, depot))
        for numero in a_fermer:
            gh(
                [
                    "issue",
                    "close",
                    str(numero),
                    "-R",
                    depot,
                    "--reason",
                    "not planned",
                    "--comment",
                    f"Doublon de #{garde} : deux jobs du même passage ont signalé "
                    f"le même rouge en même temps ({SCRIPT}, #3665).",
                ]
            )
            print(f"signaler_echec_ci : #{numero} fermé, doublon de #{garde}")
        return garde, a_fermer
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f"::warning::signaler_echec_ci : relecture des doublons impossible ({e})")
        return None, []


def corps(env: dict, causes: list[str]) -> str:
    """L'exécution courante, et elle seule (`standards/07` §4)."""
    lignes = [f"- `{c.replace('`', '')}`" for c in causes[:CAUSES_CITEES]]
    if len(causes) > CAUSES_CITEES:
        lignes.append(f"- … et {len(causes) - CAUSES_CITEES} autre(s)")
    if not causes:
        lignes = ["- illisible : l'étape tombée n'a pas pu être lue"]
    dites = "\n".join(lignes)
    adresse = f"{env.get('GITHUB_SERVER_URL', 'https://github.com')}/{env.get('GITHUB_REPOSITORY', '?')}"
    return (
        f"Le workflow « {env.get('GITHUB_WORKFLOW', '?')} » a échoué "
        f"({env.get('GITHUB_EVENT_NAME', '?')}, job `{env.get('GITHUB_JOB', '?')}`, "
        f"commit {env.get('GITHUB_SHA', '?')[:8]}) : "
        f"{adresse}/actions/runs/{env.get('GITHUB_RUN_ID', '?')}\n\nCause :\n{dites}\n\n"
        f"Signalé par `{SCRIPT}`. Un échec suivant du même workflow s'ajoute ici en "
        f"commentaire, au plus un par cause toutes les {DELAI_HEURES} h ; fermer quand il est "
        f"revenu au vert, avec le passage qui le prouve.\n"
        + "\n".join(map(marque, causes))
    )


def signaler(env: dict, gh, dormir=time.sleep, maintenant=None) -> int:
    """gh(arguments) → stdout, ou lève CalledProcessError ; injecté, comme `dormir` et l'heure."""
    maintenant = maintenant or datetime.now(timezone.utc)
    oui, raison = concerne(env)
    if not oui:
        print(f"signaler_echec_ci : rien à signaler ({raison})")
        if env.get("GITHUB_EVENT_NAME") == "pull_request" and "RUNNER_NAME" in env:
            #  L'essai de chaque PR : la lecture que le vrai rouge fera, avec le même jeton.
            _essayer_la_lecture(env, gh)
        return 0
    depot, workflow = env.get("GITHUB_REPOSITORY", ""), env.get("GITHUB_WORKFLOW", "")
    if not depot or not workflow:
        print(
            "::error::GITHUB_REPOSITORY ou GITHUB_WORKFLOW absent : rien n'a été signalé"
        )
        return 1
    try:
        ouverts = _lister(gh, depot)
        causes = causes_du_rouge(env, gh, dormir)
        ouvert, _ = doublons(workflow, ouverts)
        if ouvert is not None:
            _completer(gh, env, ouvert, causes, maintenant)
            return 0
        base = [
            "issue",
            "create",
            "-R",
            depot,
            "--title",
            titre(workflow),
            "--body",
            corps(env, causes),
        ]
        try:
            cree = gh(base + [a for e in ETIQUETTES for a in ("--label", e)]).strip()
        except subprocess.CalledProcessError:
            #  Une étiquette renommée ne doit pas taire l'alerte : le ticket part sans elle.
            cree = gh(base).strip()
        print(cree)
        garde, fermes = _fermer_doublons(gh, depot, workflow, dormir)
        if garde is not None and cree.rsplit("/", 1)[-1] in map(str, fermes):
            _completer(gh, env, garde, causes, maintenant)
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f"::error::signaler_echec_ci : le ticket n'a pas pu être ouvert ({e})")
        return 1


def _essayer_la_lecture(env: dict, gh) -> None:
    lues, raison = 0, "aucun job à ce runner"
    try:
        lues = len(_etapes(env, gh))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        raison = str(e)
    dit = f"{lues} étapes de ce job lues" if lues else f"cause illisible ({raison})"
    print(f"{'' if lues else '::warning::'}signaler_echec_ci : essai — {dit}")


def _gh_reel(args: list[str]) -> str:
    return subprocess.run(
        ["gh", *args], capture_output=True, text=True, check=True
    ).stdout


def autotest() -> int:
    echecs = 0

    def cas(libelle, obtenu, attendu):
        nonlocal echecs
        ok = obtenu == attendu
        echecs += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {libelle} → {obtenu!r}")

    ga = {"GITHUB_ACTIONS": "true"}
    cas(
        "push sur main",
        concerne({**ga, "GITHUB_EVENT_NAME": "push", "GITHUB_REF": PRODUCTION})[0],
        True,
    )
    cas("passage planifié", concerne({**ga, "GITHUB_EVENT_NAME": "schedule"})[0], True)
    cas(
        "lancé à la main sur main",
        concerne(
            {**ga, "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": PRODUCTION}
        )[0],
        True,
    )
    cas(
        "pull request",
        concerne(
            {
                **ga,
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_REF": "refs/pull/3/merge",
            }
        )[0],
        False,
    )
    cas(
        "lancé à la main sur une branche",
        concerne(
            {
                **ga,
                "GITHUB_EVENT_NAME": "workflow_dispatch",
                "GITHUB_REF": "refs/heads/dev",
            }
        )[0],
        False,
    )
    cas(
        "hors de GitHub Actions (rejeu)",
        concerne({"GITHUB_EVENT_NAME": "push", "GITHUB_REF": PRODUCTION})[0],
        False,
    )

    hier = [{"number": 7, "title": titre("CI")}, {"number": 8, "title": "autre"}]
    env = {
        **ga,
        "GITHUB_REPOSITORY": "o/d",
        "GITHUB_WORKFLOW": "CI",
        "GITHUB_EVENT_NAME": "schedule",
        "GITHUB_REF": PRODUCTION,
        "GITHUB_RUN_ID": "42",
        "GITHUB_SHA": "abcdef0123",
        "GITHUB_JOB": "j",
    }

    def simule(
        ouverts,
        refuse_etiquette=False,
        panne=False,
        e=env,
        relus=None,
        relecture_en_panne=False,
    ):
        """`relus` : ce que rend la relecture après la création (défaut : `ouverts`)."""
        appels, listes = [], []

        def gh(args):
            appels.append(args)
            if panne:
                raise subprocess.CalledProcessError(1, "gh")
            if args[:2] == ["issue", "list"]:
                listes.append(args)
                if len(listes) == 1:
                    return json.dumps(ouverts)
                if relecture_en_panne:
                    raise subprocess.CalledProcessError(1, "gh")
                return json.dumps(ouverts if relus is None else relus)
            if args[0] == "api":  # les causes : `test_alerte_ci_causes.py`
                return json.dumps({"jobs": []} if "/actions/" in args[-1] else [])
            if refuse_etiquette and "--label" in args:
                raise subprocess.CalledProcessError(1, "gh")
            return "https://github.com/o/d/issues/9\n"

        return signaler(e, gh, dormir=lambda s: None), appels

    def creation(appels):
        return [a for a in appels if a[:2] == ["issue", "create"]][-1]

    def fermetures(appels):
        return [a[2] for a in appels if a[:2] == ["issue", "close"]]

    code, appels = simule([])
    cas(
        "création : la commande part, étiquetée",
        (code, "--label" in creation(appels)),
        (0, True),
    )
    cas(
        "création : le corps cite le passage",
        "/o/d/actions/runs/42"
        in creation(appels)[creation(appels).index("--body") + 1],
        True,
    )
    cas("dédoublonnage : commentaire", simule(hier)[1][-1][:2], ["issue", "comment"])
    code, appels = simule([], refuse_etiquette=True)
    cas(
        "étiquette refusée : le ticket part sans elle",
        (code, "--label" in creation(appels)),
        (0, False),
    )

    #  La course (#3665) : deux jobs du même passage créent chacun un ticket à la
    #  même seconde. Celui qui relit en dernier voit les deux et ferme le plus récent.
    deux = [
        {"number": 3654, "title": titre("CI")},
        {"number": 3655, "title": titre("CI")},
        {"number": 3600, "title": "autre"},
    ]
    cas("doublons : le plus ancien est gardé", doublons("CI", deux), (3654, [3655]))
    cas(
        "doublons : un seul ticket, rien à fermer", doublons("CI", deux[:1]), (3654, [])
    )
    cas("doublons : aucun ticket", doublons("CI", []), (None, []))
    code, appels = simule([], relus=deux)
    cas(
        "course : le plus récent est fermé, en doublon",
        (code, fermetures(appels)),
        (0, ["3655"]),
    )
    ferme = [a for a in appels if a[:2] == ["issue", "close"]]
    cas(
        "course : la fermeture nomme le ticket gardé",
        bool(ferme) and "#3654" in ferme[0][ferme[0].index("--comment") + 1],
        True,
    )
    cas("sans course : aucune fermeture", fermetures(simule([], relus=deux[:1])[1]), [])
    code, appels = simule([], relecture_en_panne=True)
    cas(
        "relecture en panne : le ticket créé reste, sortie 0",
        (code, fermetures(appels), any(a[:2] == ["issue", "create"] for a in appels)),
        (0, [], True),
    )
    cas("gh en panne : sortie 1, jamais un faux succès", simule([], panne=True)[0], 1)
    cas(
        "PR sans runner : aucun appel à gh",
        simule([], e={**env, "GITHUB_EVENT_NAME": "pull_request"}),
        (0, []),
    )
    cas(
        "dépôt absent : sortie 1",
        signaler({**ga, "GITHUB_EVENT_NAME": "schedule"}, lambda a: "[]"),
        1,
    )
    print("== TOUS OK ==" if not echecs else f"== {echecs} ÉCHEC(S) ==")
    return 1 if echecs else 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--signaler", action="store_true")
    g.add_argument("--retenir", action="store_true")
    g.add_argument("--selftest", action="store_true")
    args = p.parse_args()
    if args.retenir:
        retenir(sys.stdin.read(), dict(os.environ))
        return 0
    return autotest() if args.selftest else signaler(dict(os.environ), _gh_reel)


if __name__ == "__main__":
    sys.exit(main())

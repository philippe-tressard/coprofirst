#!/usr/bin/env python3
"""Le ROBOT DE TRI des signalements — lancé par le workflow du dépôt PRIVÉ
`coprofirst-signalements` (source : `infra/signalements/tri-signalements.yml`, spec §5,
lot 4, #3735).

    python scripts/trier_signalement.py [--numero N] [--ecrire]

Sans `--numero`, il trie les tickets qui l'attendent (au plus `PAR_PASSAGE`). Sans
`--ecrire`, il est À BLANC : il lit, fait juger l'agent, et n'écrit rien.

Les trois barrières, dans l'ordre :
1. l'agent (`claude -p`) ne reçoit que la lecture des sources publiques — le logiciel et
   ses deux apps —, ni jeton GitHub, ni outil qui exécute, ni réseau (`--restricted`,
   `--tools Read,Grep,Glob`), et un environnement réduit à sa clé ; les outils qu'il a
   réellement reçus se relisent dans sa sortie (`tri.OUTILS_AGENT`) ;
2. son verdict est rejugé par `tri.Verdict` (format fermé) ;
3. seuls les gestes de `tri.planifier` sont joués, sous l'identité de l'App robot.

Le journal ne porte que des numéros, des cas et des comptes — jamais un titre ni un texte :
un titre est le texte d'un utilisateur, et le journal d'Actions se garde 90 jours.

Environnement : `GH_TOKEN` (jeton d'installation de l'App robot), `ANTHROPIC_API_KEY`,
`DEPOT` (le dépôt privé), `SOURCES` (le répertoire des clones lus par l'agent :
`coprofirst`, `coprofirst-ios`, `coprofirst-android`), `TRI_MODELE` (défaut `sonnet`).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from urllib.parse import quote
from pathlib import Path
from typing import Optional

import httpx
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.utils.remontees_bug import tri  # noqa: E402
from app.utils.remontees_bug.github import API, ENTETES  # noqa: E402

#: Un passage trie au plus ce nombre de tickets : un afflux ne vide pas le budget.
PAR_PASSAGE = 3
#: Le plafond de dépense de l'agent, par ticket (estimation du CLI).
BUDGET_USD = "2"
CONSIGNE = Path(__file__).resolve().parents[2] / "infra" / "signalements" / "tri" / "consigne.md"
#: Le délai d'un passage de l'agent : `PAR_PASSAGE` fois lui tient sous le `timeout-minutes`
#: du workflow. Il lit trois dépôts : cinq minutes ne suffisaient plus.
DELAI_AGENT_S = 600


@dataclass(frozen=True)
class Agent:
    """Un agent du robot : sa consigne, le format fermé de sa sortie, ses outils et son
    plafond. Le trieur ici ; le correcteur et le relecteur du palier 2
    (`corriger_signalement.py`) passent par la même commande et la même lecture."""

    consigne: Path
    verdict: type[BaseModel]
    schema: dict
    outils: tuple[str, ...] = tri.OUTILS_AGENT
    #: Les règles de `--allowedTools` : les outils, éventuellement bornés à un chemin.
    autorises: tuple[str, ...] = tri.OUTILS_AGENT
    budget: str = BUDGET_USD


TRIEUR = Agent(CONSIGNE, tri.Verdict, tri.schema_du_verdict())


def commande_agent(modele: str, agent: Agent = TRIEUR) -> list[str]:
    """PURE. L'agent : ses seuls outils, sans réglages ni serveurs du dépôt, sortie au schéma.

    🔴 Jamais `--bare` (#3735) : il pose `CLAUDE_CODE_SIMPLE`, qui ne laisse que `Read` —
    l'agent du 21/12/2026 n'a pu ni lister ni chercher. `--restricted` ignore déjà les
    réglages du dépôt, `--strict-mcp-config` ses serveurs ; les outils sont accordés par
    `--allowedTools`, seule voie que `dontAsk` laisse passer.
    """
    return [
        "claude",
        "--restricted",
        "--strict-mcp-config",
        "-p",
        "--tools",
        ",".join(agent.outils),
        "--allowedTools",
        ",".join(agent.autorises),
        "--permission-mode",
        "dontAsk",
        "--model",
        modele,
        "--max-budget-usd",
        agent.budget,
        "--no-session-persistence",
        "--output-format",
        "stream-json",
        "--verbose",
        "--json-schema",
        json.dumps(agent.schema),
    ]


def environnement_agent() -> dict[str, str]:
    """L'environnement de l'agent : sa clé, et rien d'autre de secret — ni télémétrie ni mise
    à jour du CLI pendant le passage."""
    garde = ("PATH", "HOME", "LANG", "ANTHROPIC_API_KEY")
    return {
        **{k: os.environ[k] for k in garde if k in os.environ},
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }


def juger(
    donnees: str, sources: str, modele: str, agent: Agent = TRIEUR
) -> tuple[str, Optional[BaseModel], str]:
    """L'issue du passage de l'agent (`tri.lire_sortie_agent`) et son bilan chiffré — un délai
    dépassé ou un CLI absent rendent `INDISPONIBLE`, comme une erreur de l'API."""
    invite = f"{agent.consigne.read_text(encoding='utf-8')}\n\n{donnees}"
    try:
        r = subprocess.run(  # commande fixe : aucune valeur du signalement n’y entre
            commande_agent(modele, agent),
            input=invite,
            capture_output=True,
            text=True,
            cwd=sources,
            env=environnement_agent(),
            timeout=DELAI_AGENT_S,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError):
        return tri.INDISPONIBLE, None, "délai dépassé ou CLI absent"
    issue, verdict = tri.lire_sortie_agent(r.stdout, agent.verdict, agent.outils)
    return issue, verdict, tri.bilan_agent(r.stdout)


class Depot:
    """Le dépôt privé, par l'API REST sous le jeton de l'App robot."""

    def __init__(self, depot: str, jeton: str) -> None:
        entetes = {**ENTETES, "Authorization": f"Bearer {jeton}"}
        self.base = f"{API}/repos/{depot}"
        self.c = httpx.Client(headers=entetes, timeout=30)

    def _get(self, chemin: str, **params) -> list | dict:
        r = self.c.get(f"{self.base}{chemin}", params=params)
        r.raise_for_status()
        return r.json()

    def ouverts(self) -> dict[int, dict]:
        lus = self._get("/issues", state="open", labels=tri.ETIQUETTE_PERMANENTE, per_page=100)
        return {int(i["number"]): i for i in lus if "pull_request" not in i}

    def commentaires(self, numero: int) -> list[tri.Ecrit]:
        lus = self._get(f"/issues/{numero}/comments", per_page=100)
        return [
            tri.Ecrit(auteur=str((c.get("user") or {}).get("login") or ""), corps=c["body"] or "")
            for c in lus
        ]

    def jouer(self, numero: int, plan: tri.Plan) -> None:
        """Commentaires, puis l'attente levée AVANT l'état posé : une étiquette posée par
        l'App sur un ticket encore « à trier » ne doit rien relancer."""
        for corps in plan.commentaires:
            r = self.c.post(f"{self.base}/issues/{numero}/comments", json={"body": corps})
            r.raise_for_status()
        for etiquette in plan.retirer:
            r = self.c.delete(f"{self.base}/issues/{numero}/labels/{quote(etiquette)}")
            if r.status_code not in (200, 404):
                r.raise_for_status()
        r = self.c.post(f"{self.base}/issues/{numero}/labels", json={"labels": list(plan.poser)})
        r.raise_for_status()
        if plan.clore:
            etat = {"state": "closed", "state_reason": plan.clore}
            self.c.patch(f"{self.base}/issues/{numero}", json=etat).raise_for_status()


def etiquettes(ticket: dict) -> list[str]:
    return [str(e.get("name")) for e in ticket.get("labels") or []]


def trier(depot: Depot, numero_demande: Optional[int], ecrire: bool) -> int:
    """Trie les tickets qui attendent ; rend le nombre de passages où l'agent a manqué."""
    ouverts = depot.ouverts()
    numeros = [numero_demande] if numero_demande else sorted(ouverts)
    tries = manques = 0
    for numero in numeros:
        ticket = ouverts.get(numero)
        if ticket is None:
            continue
        commentaires = depot.commentaires(numero)
        if not tri.a_trier(etiquettes(ticket), commentaires):
            continue
        if tries + manques >= PAR_PASSAGE:
            print(f"#{numero} : laissé au passage suivant")
            continue
        auteur = str((ticket.get("user") or {}).get("login") or "")
        donnees = tri.donnees_pour_l_agent(
            str(ticket["title"]), tri.Ecrit(auteur=auteur, corps=ticket["body"] or ""), commentaires
        )
        issue, verdict, bilan = juger(
            donnees, os.environ["SOURCES"], os.environ.get("TRI_MODELE") or "sonnet"
        )
        print(f"#{numero} : agent — {bilan}")
        if issue == tri.INDISPONIBLE:
            print(f"#{numero} : agent indisponible — rien n’est touché")
            manques += 1
            continue
        plan = tri.planifier(
            verdict, tri.a_retirer(etiquettes(ticket)), tri.questions_posees(commentaires)
        )
        print(
            f"#{numero} : {verdict.cas if verdict else issue} — poser {', '.join(plan.poser)} ;"
            f" retirer {', '.join(plan.retirer)} ; {len(plan.commentaires)} commentaire(s)"
            f"{' ; clore' if plan.clore else ''}"
        )
        if ecrire:
            depot.jouer(numero, plan)
        tries += 1
    print(f"{tries} ticket(s) trié(s){'' if ecrire else ' — à blanc, rien n’est écrit'}.")
    return manques


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--numero", type=int)
    p.add_argument("--ecrire", action="store_true")
    args = p.parse_args()
    depot = Depot(os.environ["DEPOT"], os.environ["GH_TOKEN"])
    return 1 if trier(depot, args.numero, args.ecrire) else 0


if __name__ == "__main__":
    sys.exit(main())

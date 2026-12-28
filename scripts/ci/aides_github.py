"""L'API GitHub et l'issue unique d'un contrôle périodique, écrites une fois.

Sorties de `plafonds_jobs.py` quand `rendement_controles.py` en a eu besoin (28/12/2026) :
lire l'historique de la CI, puis tenir UNE issue par contrôle. Une réponse qu'on ne peut pas
lire lève `Inconnu` : l'appelant sort en code 2, jamais en OK (`standards/04` §1).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
API = "https://api.github.com"


class Inconnu(Exception):
    """La mesure ne peut pas se faire : API injoignable, refus, réponse illisible."""


def depot() -> str:
    if d := os.environ.get("GITHUB_REPOSITORY"):
        return d
    try:
        url = subprocess.run(
            ["git", "-C", str(RACINE), "remote", "get-url", "origin"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as e:
        raise Inconnu(f"dépôt introuvable (ni GITHUB_REPOSITORY ni origin) : {e}") from e
    m = re.search(r"github\.com[:/](.+?)(\.git)?$", url)
    if not m:
        raise Inconnu(f"remote origin hors GitHub : {url}")
    return m.group(1)


def lire(chemin: str, jeton: str) -> dict | list | None:
    """Une réponse de l'API ; None pour un 404 (workflow jamais exécuté)."""
    requete = urllib.request.Request(
        API + chemin,
        headers={
            "Authorization": f"Bearer {jeton}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "coprofirst-mesures-ci",
        },
    )
    try:
        with urllib.request.urlopen(requete, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise Inconnu(f"API {chemin} : HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise Inconnu(f"API {chemin} : {e}") from e


def issue_ouverte(titre: str) -> int | None:
    """Le numéro de l'issue ouverte qui porte exactement ce titre (gh, `GH_TOKEN`)."""
    liste = subprocess.run(
        ["gh", "issue", "list", "--state", "open", "--search", f'in:title "{titre}"',
         "--json", "number,title"],
        capture_output=True, text=True, check=True,
    ).stdout
    return next((i["number"] for i in json.loads(liste or "[]") if i["title"] == titre), None)

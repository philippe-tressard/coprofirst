"""Le transport vers GitHub : la GitHub App « CoproFirst Signalements » (spec §2).

L'App est installée sur le SEUL dépôt privé des signalements, avec la seule permission
`Issues : read & write`. Ses tickets portent son nom, jamais celui de l'éditeur : ils ne
se confondent pas avec les siens.

Le chemin : un JWT RS256 signé de la clé privée de l'App (10 minutes au plus), échangé
contre un jeton d'installation (une heure), qui ouvre le ticket. Rien n'est gardé : un
envoi toutes les dix minutes au plus ne justifie pas un cache de jeton.

🔴 La clé ne vit que dans le `.env` de la référence (`Settings.remontee_github_cle`,
déclarée secrète dans `reglages_environnement.json`) ; aucun journal ne la porte, ni le
jeton, ni le texte envoyé — un motif d'échec ne cite que le statut HTTP.
"""

from __future__ import annotations

import base64
from datetime import timedelta, timezone
from typing import Optional

import httpx
import jwt

from app.config import get_settings
from app.utils import horloge

API = "https://api.github.com"
#: Le dépôt PRIVÉ des signalements — jamais le dépôt public du code.
DEPOT = "philippe-tressard/coprofirst-signalements"
#: Les étiquettes d'un ticket neuf : la famille, et l'état que la tâche de tri relève.
ETIQUETTES = ("signalement-utilisateur", "à trier")
ENTETES = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "CoproFirst-Remontees",
}
DELAI_S = 15


class RemonteeImpossible(Exception):
    """L'envoi n'a pas abouti — le message est un motif en clair, sans donnée."""


def configuree() -> bool:
    """La référence a-t-elle reçu les trois réglages de l'App ?"""
    s = get_settings()
    return bool(
        s.remontee_github_app_id and s.remontee_github_installation_id and s.remontee_github_cle
    )


def _jwt_de_l_app() -> str:
    s = get_settings()
    try:
        pem = base64.b64decode(s.remontee_github_cle, validate=True)
    except ValueError as exc:
        raise RemonteeImpossible("clé de l'App illisible (base64 attendu)") from exc
    maintenant = horloge.maintenant().replace(tzinfo=timezone.utc)
    charge = {
        #  Une minute en arrière : l'horloge de GitHub peut avancer sur la nôtre.
        "iat": int((maintenant - timedelta(seconds=60)).timestamp()),
        "exp": int((maintenant + timedelta(minutes=9)).timestamp()),
        "iss": s.remontee_github_app_id,
    }
    try:
        return jwt.encode(charge, pem, algorithm="RS256")
    except (ValueError, TypeError, jwt.PyJWTError) as exc:
        raise RemonteeImpossible("clé de l'App refusée à la signature") from exc


def _jeton_d_installation(client: httpx.Client) -> str:
    installation = get_settings().remontee_github_installation_id
    r = client.post(
        f"{API}/app/installations/{installation}/access_tokens",
        headers={**ENTETES, "Authorization": f"Bearer {_jwt_de_l_app()}"},
    )
    if r.status_code != 201:
        raise RemonteeImpossible(f"jeton d'installation refusé (HTTP {r.status_code})")
    return r.json()["token"]


def ouvrir_ticket(titre: str, corps: str, *, client: Optional[httpx.Client] = None) -> int:
    """Ouvre le ticket dans le dépôt privé et rend son numéro — ou lève `RemonteeImpossible`."""
    if not configuree():
        raise RemonteeImpossible("App GitHub non configurée")
    propre = client is None
    client = client or httpx.Client(timeout=DELAI_S)
    try:
        jeton = _jeton_d_installation(client)
        r = client.post(
            f"{API}/repos/{DEPOT}/issues",
            headers={**ENTETES, "Authorization": f"Bearer {jeton}"},
            json={"title": titre, "body": corps, "labels": list(ETIQUETTES)},
        )
        if r.status_code != 201:
            raise RemonteeImpossible(f"ticket refusé (HTTP {r.status_code})")
        return int(r.json()["number"])
    except httpx.HTTPError as exc:
        raise RemonteeImpossible(f"GitHub injoignable ({type(exc).__name__})") from exc
    finally:
        if propre:
            client.close()

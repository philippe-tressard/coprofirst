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
from datetime import datetime, timedelta, timezone
from typing import Callable, NamedTuple, Optional, TypeVar
from urllib.parse import quote

import httpx
import jwt

from app.config import get_settings
from app.utils import horloge
from app.utils.remontees_bug.contrat import APP_DES_NOEUDS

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
T = TypeVar("T")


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


class TicketDisparu(RemonteeImpossible):
    """Le ticket n'existe plus (purgé, supprimé) : son suivi s'arrête, sans réessayer."""


def _appeler(geste: Callable[[httpx.Client, dict], T], client: Optional[httpx.Client]) -> T:
    """Le seul chemin vers l'API : la configuration, le jeton, les erreurs de transport."""
    if not configuree():
        raise RemonteeImpossible("App GitHub non configurée")
    propre = client is None
    client = client or httpx.Client(timeout=DELAI_S)
    try:
        entetes = {**ENTETES, "Authorization": f"Bearer {_jeton_d_installation(client)}"}
        return geste(client, entetes)
    except httpx.HTTPError as exc:
        raise RemonteeImpossible(f"GitHub injoignable ({type(exc).__name__})") from exc
    finally:
        if propre:
            client.close()


def _exiger(r: httpx.Response, attendu: int, quoi: str) -> httpx.Response:
    if r.status_code in (404, 410):
        raise TicketDisparu(f"{quoi} : ticket introuvable (HTTP {r.status_code})")
    if r.status_code != attendu:
        raise RemonteeImpossible(f"{quoi} refusé (HTTP {r.status_code})")
    return r


def ouvrir_ticket(titre: str, corps: str, *, client: Optional[httpx.Client] = None) -> int:
    """Ouvre le ticket dans le dépôt privé et rend son numéro — ou lève `RemonteeImpossible`."""

    def geste(c: httpx.Client, entetes: dict) -> int:
        r = c.post(
            f"{API}/repos/{DEPOT}/issues",
            headers=entetes,
            json={"title": titre, "body": corps, "labels": list(ETIQUETTES)},
        )
        return int(_exiger(r, 201, "ticket").json()["number"])

    return _appeler(geste, client)


class Commentaire(NamedTuple):
    """Ce que le relais lit d'un commentaire — rien d'autre n'en sort de ce module."""

    id: int
    numero: int
    corps: str
    association: str
    auteur: str


#: Au plus autant de pages de commentaires par passage : la fenêtre est courte.
PAGES_MAX = 5


def commentaires_depuis(
    depuis: datetime, *, client: Optional[httpx.Client] = None
) -> list[Commentaire]:
    """Les commentaires du dépôt écrits ou modifiés depuis `depuis` (UTC naïf) — UN appel
    par page pour tout le dépôt, et non un par ticket."""

    def geste(c: httpx.Client, entetes: dict) -> list[Commentaire]:
        rendus: list[Commentaire] = []
        for page in range(1, PAGES_MAX + 1):
            r = c.get(
                f"{API}/repos/{DEPOT}/issues/comments",
                headers=entetes,
                params={
                    "since": depuis.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "sort": "created",
                    "direction": "asc",
                    "per_page": 100,
                    "page": page,
                },
            )
            lus = _exiger(r, 200, "commentaires").json()
            for brut in lus:
                numero = str(brut.get("issue_url", "")).rsplit("/", 1)[-1]
                if not numero.isdigit():
                    continue
                rendus.append(
                    Commentaire(
                        id=int(brut["id"]),
                        numero=int(numero),
                        corps=str(brut.get("body") or ""),
                        association=str(brut.get("author_association") or ""),
                        auteur=str((brut.get("user") or {}).get("login") or ""),
                    )
                )
            if len(lus) < 100:
                break
        return rendus

    return _appeler(geste, client)


def commenter(numero: int, corps: str, *, client: Optional[httpx.Client] = None) -> int:
    """Ajoute un commentaire au ticket et rend son identifiant."""

    def geste(c: httpx.Client, entetes: dict) -> int:
        r = c.post(
            f"{API}/repos/{DEPOT}/issues/{numero}/comments", headers=entetes, json={"body": corps}
        )
        return int(_exiger(r, 201, "commentaire").json()["id"])

    return _appeler(geste, client)


def clore(numero: int, *, client: Optional[httpx.Client] = None) -> None:
    """Ferme le ticket, « non planifié » : l'auteur n'a pas répondu."""

    def geste(c: httpx.Client, entetes: dict) -> None:
        r = c.patch(
            f"{API}/repos/{DEPOT}/issues/{numero}",
            headers=entetes,
            json={"state": "closed", "state_reason": "not_planned"},
        )
        _exiger(r, 200, "clôture")

    _appeler(geste, client)


def tickets_etiquetes(
    etiquette: str, *, ouverts: bool = False, client: Optional[httpx.Client] = None
) -> list[dict]:
    """Les tickets du dépôt privé qui portent cette étiquette, tels que GitHub les rend."""

    def geste(c: httpx.Client, entetes: dict) -> list[dict]:
        r = c.get(
            f"{API}/repos/{DEPOT}/issues",
            headers=entetes,
            params={
                "labels": etiquette,
                "state": "open" if ouverts else "all",
                "sort": "updated",
                "per_page": 20,
            },
        )
        return _exiger(r, 200, "liste des tickets").json()

    return _appeler(geste, client)


def poser_etat(
    titre: str,
    corps: str,
    etiquette: str,
    connus: list[dict],
    *,
    client: Optional[httpx.Client] = None,
) -> None:
    """Réécrit le ticket d'état de l'App, ou l'ouvre s'il n'existe pas (`etat_site`).

    L'étiquette doit déjà exister : c'est par elle que le ticket se retrouve, et un ticket
    ouvert sans elle se rouvrirait au passage suivant."""
    a_moi = [t for t in connus if (t.get("user") or {}).get("login") == APP_DES_NOEUDS]

    def geste(c: httpx.Client, entetes: dict) -> None:
        base = f"{API}/repos/{DEPOT}"
        if a_moi:
            r = c.patch(
                f"{base}/issues/{int(a_moi[0]['number'])}", headers=entetes, json={"body": corps}
            )
            _exiger(r, 200, "état du site")
            return
        r = c.get(f"{base}/labels/{quote(etiquette)}", headers=entetes)
        if r.status_code != 200:
            raise RemonteeImpossible(f"étiquette d'état absente (HTTP {r.status_code})")
        neuf = {"title": titre, "body": corps, "labels": [etiquette]}
        _exiger(c.post(f"{base}/issues", headers=entetes, json=neuf), 201, "ticket d'état")

    _appeler(geste, client)

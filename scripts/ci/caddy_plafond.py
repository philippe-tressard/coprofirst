"""Le plafond du corps de Caddy laisse passer le plus gros fichier que l'API admet (#3666).

POURQUOI — le `Caddyfile` plafonne le corps des requêtes de `/api/*` (`request_body
max_size`, #2164) ; l'API plafonne chaque famille de fichiers (`FAMILLES`,
`api/app/utils/fichiers.py`). Les deux s'écrivent en deux unités (`40MB` décimal
chez Caddy, `plafond_mo × 1024²` dans l'API) et en deux endroits : rien ne disait
que le plus gros fichier admis par l'API passait encore Caddy. Depuis Caddy 2.11.8,
le refus (413) part dès l'en-tête `Content-Length`, avant tout octet relayé.

Ce module porte la règle (PURE) et l'envoi ; `caddy_variantes.py` l'éprouve sur un
vrai Caddy, entre ses amonts factices :

- un corps au plus gros plafond de `FAMILLES`, plus l'enveloppe multipart, est
  RELAYÉ en entier à l'API (l'amont factice le renvoie : on compte ses octets) ;
- un corps d'un octet au-delà de `max_size` est refusé en 413.

Le `max_size` se lit dans la sortie de `caddy adapt`, en octets — jamais dans le texte.
"""

from __future__ import annotations

import http.client
import re
import select
import socket
from pathlib import Path

FICHIERS_API = (
    Path(__file__).resolve().parents[2] / "api" / "app" / "utils" / "fichiers.py"
)
#  L'enveloppe multipart d'un fichier (bornes, en-têtes de partie, champs du
#  formulaire : titre, rattachement) : quelques centaines d'octets en pratique.
ENVELOPPE = 64 * 1024
CHEMIN_ECHO = "/api/echo-corps"


def plafond_api(texte: str) -> int:
    """PURE. Le plus gros plafond de `FAMILLES`, en octets (l'API compte en 1024²)."""
    plafonds = [int(v) for v in re.findall(r"plafond_mo\s*=\s*(\d+)", texte)]
    if not plafonds:
        raise SystemExit(f"INCONNU — aucun `plafond_mo=` lu dans {FICHIERS_API}")
    return max(plafonds) * 1024 * 1024


def max_size(config: dict) -> int | None:
    """PURE. Le `max_size` du gestionnaire `request_body` de la configuration adaptée."""
    tailles: list[int] = []

    def parcourir(noeud: object) -> None:
        if isinstance(noeud, dict):
            if noeud.get("handler") == "request_body" and "max_size" in noeud:
                tailles.append(int(noeud["max_size"]))
            for v in noeud.values():
                parcourir(v)
        elif isinstance(noeud, list):
            for v in noeud:
                parcourir(v)

    parcourir(config)
    return min(tailles) if tailles else None


def envois(plafond: int, limite: int) -> list[tuple[int, bool]]:
    """PURE. (taille du corps, 413 attendu) : le plus gros fichier passe, au-delà refusé."""
    return [(plafond + ENVELOPPE, False), (limite + 1, True)]


def poster(port: str, taille: int) -> tuple[int | None, int]:
    """Envoie un corps de `taille` octets ; rend (statut, octets du corps reçu).

    Les en-têtes partent d'abord : un refus sur `Content-Length` arrive avant le
    corps, et s'écrire dans une connexion que Caddy ferme ne le masque pas.
    """
    s = socket.create_connection(("127.0.0.1", int(port)), timeout=60)
    try:
        s.sendall(
            (
                f"POST {CHEMIN_ECHO} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
                f"Content-Type: application/octet-stream\r\nContent-Length: {taille}\r\n"
                "Connection: close\r\n\r\n"
            ).encode()
        )
        pret, _, _ = select.select([s], [], [], 1.0)
        if not pret:
            bloc, reste = b"\0" * (1 << 20), taille
            try:
                while reste:
                    n = min(reste, len(bloc))
                    s.sendall(bloc[:n])
                    reste -= n
            except OSError:
                pass
        #  `HTTPResponse` défait l'encodage par morceaux : on compte le corps, pas
        #  ses en-têtes de morceau.
        reponse = http.client.HTTPResponse(s)
        reponse.begin()
        statut, recu = reponse.status, 0
        while morceau := reponse.read(1 << 20):
            recu += len(morceau)
        return statut, recu
    except (OSError, http.client.HTTPException):
        return None, 0
    finally:
        s.close()


def juger(
    taille: int, refus: bool, statut: int | None, recu: int, limite: int
) -> str | None:
    """PURE. La faute d'un envoi, ou None : refusé à tort, relayé incomplet, accepté à tort."""
    if refus:
        return (
            None
            if statut == 413
            else f"{taille} octets au-delà de max_size → {statut}, attendu 413"
        )
    if statut != 200:
        return (
            f"le plus gros fichier admis par l'API ({taille} octets) refusé → {statut} "
            f"(max_size {limite})"
        )
    if recu != taille:
        return f"le plus gros fichier admis par l'API relayé incomplet : {recu}/{taille} octets"
    return None


def eprouver_envois(port: str, config: dict, variante: str) -> list[str]:
    """Les envois de `envois()`, jugés à leurs réponses : la liste des fautes."""
    limite = max_size(config)
    if limite is None:
        return [f"{variante} : aucun `request_body max_size` dans la configuration"]
    plafond = plafond_api(FICHIERS_API.read_text(encoding="utf-8"))
    fautes = []
    for taille, refus in envois(plafond, limite):
        statut, recu = poster(port, taille)
        print(
            f"{variante} : corps de {taille} octets (max_size {limite}) → {statut}, {recu} relayés"
        )
        faute = juger(taille, refus, statut, recu, limite)
        if faute:
            fautes.append(f"{variante} : {faute}")
    return fautes


def plafond_abaisse(caddyfile: str) -> str:
    """Le témoin fautif (PURE) : `max_size` sous le plus gros plafond de l'API."""
    plafond = plafond_api(FICHIERS_API.read_text(encoding="utf-8"))
    return re.sub(r"max_size \S+", f"max_size {plafond // 2}", caddyfile, count=1)


def autotest() -> list[tuple[str, bool]]:
    """Les cas PURS, joués par `caddy_variantes.py --selftest`."""
    config = {"apps": {"x": [{"handler": "request_body", "max_size": 40000000}]}}
    return [
        (
            "plafond de l'API : le plus gros, en 1024²",
            plafond_api("a plafond_mo=5 b plafond_mo=30") == 30 * 1048576,
        ),
        (
            "plafond de l'API réel lu",
            plafond_api(FICHIERS_API.read_text(encoding="utf-8")) > 0,
        ),
        ("max_size lu dans le JSON adapté", max_size(config) == 40000000),
        ("max_size absent → None", max_size({"apps": {}}) is None),
        (
            "témoin : max_size abaissé sous l'API",
            plafond_abaisse("\tmax_size 40MB\n")
            == f"\tmax_size {plafond_api(FICHIERS_API.read_text(encoding='utf-8')) // 2}\n",
        ),
        (
            "juger : relayé en entier → aucune faute",
            juger(10, False, 200, 10, 20) is None,
        ),
        (
            "juger : 200 mais incomplet → faute",
            "incomplet" in (juger(10, False, 200, 9, 20) or ""),
        ),
        (
            "juger : plus gros refusé → faute",
            "refusé" in (juger(10, False, 413, 0, 20) or ""),
        ),
        ("juger : au-delà, 413 → aucune faute", juger(21, True, 413, 0, 20) is None),
        (
            "juger : au-delà accepté → faute",
            "attendu 413" in (juger(21, True, 200, 21, 20) or ""),
        ),
        (
            "envois : le plus gros passe, au-delà 413",
            envois(10, 20) == [(10 + ENVELOPPE, False), (21, True)],
        ),
    ]

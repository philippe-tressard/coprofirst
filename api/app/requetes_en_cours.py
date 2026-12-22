"""Ce que l'API servait : les requêtes lentes, et la boucle figée dite SANS elle (#3900).

🔴 Le 22/12/2026 (#3897), la boucle d'événements de l'API s'est figée. Rien ne disait
quelles requêtes étaient en cours, ni où la boucle attendait : uvicorn ne tient pas de
journal d'accès (#1300), Caddy n'écrit une requête qu'à sa fin, et le conteneur a été
tué (sortie 137) — un vidage à l'arrêt n'aurait rien écrit. La cause a été établie à la
main, en croisant des journaux sur un conteneur arrêté.

Deux lignes, et rien d'autre :

- **une requête lente** (au-delà de `SEUIL_LENTE`) : `WARNING hostachy.requetes`,
  méthode, gabarit de route, code rendu (« abandonnée » sans réponse), durée ;
- **la boucle figée** : un fil de garde, HORS de la boucle, lit un battement qu'elle pose
  chaque seconde. Muette depuis `SEUIL_FIGEE` : une ligne `ERROR` — le point 6 du
  pré-check la compte —, avec les requêtes en cours et la pile du fil de la boucle. Une
  par épisode, puis au plus une par `CADENCE_VIDAGE` tant qu'il dure.

🔒 Ce qui n'y paraît JAMAIS : le chemin brut, la chaîne de requête, l'hôte, une adresse,
un en-tête, un compte — seulement le GABARIT de la route (`/tickets/{ticket_id}`),
« non routée » avant le routage. La pile ne porte que fichiers, lignes et fonctions.
Décisions et mesures : #3900. 🔒 `tests/test_requetes_en_cours.py`.
"""

from __future__ import annotations

import asyncio
import itertools
import logging
import sys
import threading
import time
import traceback
from contextlib import contextmanager
from typing import Iterator

logger = logging.getLogger("hostachy.requetes")

#: Au-delà, une requête se journalise (s). Mesuré sur 6,6 jours : ~1,5 par jour (#3900).
SEUIL_LENTE = 3.0
#: Une boucle muette depuis ce délai est figée (s).
SEUIL_FIGEE = 5.0
#: Pendant un même gel, un vidage au plus par cette durée (s).
CADENCE_VIDAGE = 60.0
#: Le battement de la boucle, et le pas du fil de garde (s).
PAS = 1.0
#: Les cadres de la pile qu'on garde, les plus proches de l'attente.
CADRES = 20

_verrou = threading.Lock()
_compteur = itertools.count()
#: Les requêtes en cours : numéro → (début, scope). Le scope se lit au vidage : le
#: routage y pose la route après l'entrée.
_en_cours: dict[int, tuple[float, dict]] = {}
#: La boucle surveillée, le fil qui la fait tourner, son dernier battement.
_surveillee: dict[str, object] = {"boucle": None, "fil": None, "battement": 0.0}
_garde: threading.Thread | None = None


def gabarit(scope: dict) -> str:
    """Le gabarit de la route, jamais le chemin reçu."""
    route = scope.get("route")
    chemin = getattr(route, "path", None)
    return chemin if isinstance(chemin, str) and chemin else "non routée"


def _secondes(duree: float) -> str:
    return f"{duree:.1f}".replace(".", ",") + " s"


def ligne_lente(methode: str, route: str, statut: int | None, duree: float) -> str:
    return f"Requête lente : {methode} {route} → {statut or 'abandonnée'} en {_secondes(duree)}"


def a_vider(silence: float, dernier_vidage: float | None, maintenant: float) -> bool:
    """PURE : la boucle muette depuis `silence` s se vide-t-elle maintenant ?"""
    if silence < SEUIL_FIGEE:
        return False
    return dernier_vidage is None or maintenant - dernier_vidage >= CADENCE_VIDAGE


@contextmanager
def suivie(scope: dict, send) -> Iterator:
    """Inscrit la requête HTTP en cours le temps de la servir ; rend le `send` qui lit
    son code. Une requête lente se journalise à sa fin."""
    if scope.get("type") != "http":
        yield send
        return
    _assurer_la_garde()
    numero = next(_compteur)
    debut = time.monotonic()
    statut: list[int] = []

    async def envoyer(message) -> None:
        if message.get("type") == "http.response.start":
            statut.append(message.get("status"))
        await send(message)

    with _verrou:
        _en_cours[numero] = (debut, scope)
    try:
        yield envoyer
    finally:
        with _verrou:
            _en_cours.pop(numero, None)
        duree = time.monotonic() - debut
        if duree >= SEUIL_LENTE:
            methode = scope.get("method", "?")
            logger.warning(
                ligne_lente(methode, gabarit(scope), statut[0] if statut else None, duree)
            )


def vidage(silence: float, maintenant: float) -> str:
    """La ligne d'une boucle figée : requêtes en cours, puis la pile du fil de la boucle."""
    with _verrou:
        en_cours = sorted(_en_cours.values(), key=lambda v: v[0])
    requetes = " ; ".join(
        f"{s.get('method', '?')} {gabarit(s)} ({_secondes(maintenant - d)})" for d, s in en_cours
    )
    lignes = [
        f"Boucle de l'API figée depuis {_secondes(silence)} — "
        f"{len(en_cours)} requête(s) en cours{' : ' + requetes if requetes else ''}"
    ]
    cadre = sys._current_frames().get(_surveillee["fil"])  # la pile d’un autre fil
    if cadre is not None:
        pile = traceback.extract_stack(cadre)[-CADRES:]
        lignes.append("Pile du fil de la boucle :")
        lignes += [f"  {c.filename}:{c.lineno} dans {c.name}" for c in pile]
    return "\n".join(lignes)


def _battre(boucle: asyncio.AbstractEventLoop) -> None:
    _surveillee["battement"] = time.monotonic()
    boucle.call_later(PAS, _battre, boucle)


def _assurer_la_garde() -> None:
    """Le battement sur la boucle courante, et le fil de garde — posés une fois."""
    global _garde
    boucle = asyncio.get_running_loop()
    if _surveillee["boucle"] is not boucle:
        _surveillee.update(boucle=boucle, fil=threading.get_ident())
        _battre(boucle)
    if _garde is None or not _garde.is_alive():
        _garde = threading.Thread(target=_garder, name="garde-de-la-boucle", daemon=True)
        _garde.start()


def _garder() -> None:
    """Le fil de garde : il ne passe JAMAIS par la boucle. Il dort quand elle ne tourne pas."""
    dernier_vidage: float | None = None
    while True:
        time.sleep(PAS)
        boucle = _surveillee["boucle"]
        if boucle is None or boucle.is_closed() or not boucle.is_running():
            dernier_vidage = None
            continue
        maintenant = time.monotonic()
        silence = maintenant - float(_surveillee["battement"])
        if silence < SEUIL_FIGEE:
            dernier_vidage = None
        elif a_vider(silence, dernier_vidage, maintenant):
            logger.error(vidage(silence, maintenant))
            dernier_vidage = maintenant

"""Une lecture distante se réessaie, avec une attente croissante (#4064).

Le 25/12/2026, un `HTTP 503: Backend.max_conn reached` de raw.githubusercontent.com a rougi
« Tests Python (pytest) », check requis, sans aucun défaut dans le lot : la lecture n'était
tentée qu'une fois. Le geste s'écrit ici ; qui l'emploie garde son verdict — les essais
épuisés, la dernière erreur remonte, et l'appelant la rend INCONNUE, jamais verte.

Seule une PANNE se réessaie : un 404 ou un 403 sont des réponses, et le resteront.
"""

from __future__ import annotations

import http.client
import time
import urllib.error
from collections.abc import Callable

#: Secondes avant le deuxième, le troisième et le quatrième essai.
PAUSES_S = (3, 10, 30)
ESSAIS = len(PAUSES_S) + 1


def est_une_panne(erreur: Exception) -> bool:
    """Le serveur n'a pas pu répondre : réseau, délai, débordement (5xx, 408, 429)."""
    if isinstance(erreur, urllib.error.HTTPError):
        return erreur.code >= 500 or erreur.code in (408, 429)
    return isinstance(erreur, (OSError, http.client.HTTPException))


def avec_reessais[T](
    geste: Callable[[], T],
    *,
    panne: Callable[[Exception], bool] = est_une_panne,
    dormir: Callable[[float], None] | None = None,
) -> T:
    """`geste()`, réessayé tant que `panne(erreur)` et qu'il reste des essais."""
    for pause in PAUSES_S:
        try:
            return geste()
        except Exception as erreur:
            if not panne(erreur):
                raise
            print(f"Lecture distante en panne ({erreur}) : nouvel essai dans {pause} s")
        (dormir or time.sleep)(pause)
    return geste()

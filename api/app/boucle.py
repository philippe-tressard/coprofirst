"""Le fil de la boucle d'événements : rien n'y lit ni n'y attend la base (#3481, #3897).

## Pourquoi

L'API sert d'un seul processus, donc d'UNE boucle. Tout ce qui s'y exécute retient
toutes les requêtes : une coroutine, un intergiciel, un gestionnaire d'erreur — et,
moins visible, la **sérialisation de la réponse d'une route `def`**. FastAPI joue la
route et sa validation dans un fil du pool, puis sérialise SUR la boucle : un champ
calculé (`computed_field`) s'y évalue.

Le 22/12/2026, un champ calculé y lisait l'arbre des périmètres, donc la base. Cache
expiré, les quinze connexions tenues par les requêtes d'une page : la boucle a attendu
trente secondes une connexion qu'elle seule pouvait faire rendre — rendre la session
d'une requête passe par elle —, puis a recommencé au champ suivant. Le site a basculé.

## La règle, et qui la tient

- un champ calculé ne lit rien : un libellé qui dépend de la base se calcule à la
  LECTURE, dans le fil de la route (`utils/perimetres/servi.LieuxServis`) ;
- une valeur gardée en mémoire et relue en base ne se relit jamais ici
  (`utils/cache_relu`) ;
- et si un chemin y demande quand même une connexion, le pool la refuse plutôt que
  de l'attendre (`database.ReserveBornee`) : une réponse en erreur, jamais un site figé.

## « Pendant qu'une requête est servie »

Le démarrage (`lifespan`) tourne lui aussi dans ce fil, et il lit la base : rien n'est
encore servi, il ne retient personne. La règle ne vaut donc que sous
`requete_servie()`, que l'intergiciel le plus extérieur pose pour chaque requête
(`contexte.ResolutionCopropriete`) ; ses tâches de fond en héritent. Et que dans SA
boucle : un fil de la requête qui joue `asyncio.run(...)` fait tourner la sienne, où
la base s'attend comme dans tout fil.

🔒 `tests/aides_boucle.py` fait échouer tout test dont une requête lit la base, prend
une connexion ou consulte un cache relu dans ce fil.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

#: La boucle qui sert la requête en cours — `None` hors de toute requête. La BOUCLE, et
#: non un drapeau : le contexte d'une requête suit ses fils, et un fil qui joue
#: `asyncio.run(...)` fait tourner la sienne, qui ne retient personne.
_requete: ContextVar[asyncio.AbstractEventLoop | None] = ContextVar("requete_servie", default=None)


@contextmanager
def requete_servie() -> Iterator[None]:
    """Le bloc sert une requête : ce qui s'y exécute dans le fil de la boucle retient
    les autres. Posé par `contexte.ResolutionCopropriete`, et par lui seul."""
    try:
        boucle_du_service = asyncio.get_running_loop()
    except RuntimeError:  # posé hors de toute boucle : rien à retenir
        boucle_du_service = None
    jeton = _requete.set(boucle_du_service)
    try:
        yield
    finally:
        _requete.reset(jeton)


def dans_le_fil() -> bool:
    """Ce code s'exécute-t-il dans le fil d'une boucle ?

    `asyncio.get_running_loop()` ne réussit que là : un fil du pool (`run_in_threadpool`,
    une route `def`), une tâche planifiée ou une commande n'ont pas de boucle en cours.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


def retient_le_service() -> bool:
    """Ce code tourne-t-il dans le fil de la boucle PENDANT qu'elle sert une requête ?

    La question que posent les deux portes de la base avant d'y toucher
    (`cache_relu.valeur`, `database.ReserveBornee`) — par ce module, jamais importée
    seule : le garde-fou de la suite s'y branche.
    """
    boucle_du_service = _requete.get()
    if boucle_du_service is None:
        return False
    try:
        return asyncio.get_running_loop() is boucle_du_service
    except RuntimeError:
        return False


__all__ = ["dans_le_fil", "requete_servie", "retient_le_service"]

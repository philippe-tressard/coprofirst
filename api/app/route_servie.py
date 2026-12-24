"""La route qu'une requête a prise, et son GABARIT — la seule forme d'une adresse qu'un
journal reçoit (#3900).

🔴 Lu en production le 23/12/2026 : « Requête lente : GET /installation » pour
`/admin/installation`. Pour un routeur inclus dans un autre (un paquet, `routers/admin`),
FastAPI laisse dans `scope["route"]` la route telle que le sous-routeur la DÉCLARE, sans
le préfixe du paquet ; la route telle qu'elle est SERVIE — chemin complet, dépendances du
paquet — est son « contexte effectif ». `erreurs_globales` le savait pour les droits, mais
journalisait le chemin reçu, donc le jeton d'un `/points-conseil/lien/{jeton}` tombé en panne.

🔒 Jamais le chemin reçu : il porte des identifiants, et parfois un jeton.
`tests/test_requetes_en_cours.py`, `tests/test_erreurs_globales_pool.py`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

#: Ce que dit un journal d'une requête qu'aucune route n'a prise (ou pas encore).
NON_ROUTEE = "non routée"


def route_effective(scope: Mapping[str, Any]) -> Any | None:
    """La route telle que FastAPI la sert ; `None` avant le routage.

    Lecture d'un détail interne de FastAPI (0.165). S'il change, la route déclarée : son
    chemin et ses dépendances propres, sans ceux du paquet. Les tests le disent au
    relèvement de FastAPI (les deux ci-dessus, `test_externes_routes_reservees.py`).
    """
    effective = (scope.get("fastapi") or {}).get("effective_route_context")
    return effective if effective is not None else scope.get("route")


def gabarit(scope: Mapping[str, Any]) -> str:
    """Le gabarit complet de la route (`/admin/lots/{lot_id}`), jamais le chemin reçu."""
    chemin = getattr(route_effective(scope), "path", None)
    return chemin if isinstance(chemin, str) and chemin else NON_ROUTEE

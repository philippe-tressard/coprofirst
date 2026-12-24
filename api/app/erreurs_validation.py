"""Une donnée refusée par un schéma ne laisse pas sa VALEUR au journal (24/12/2026).

Le pendant d'`erreurs_sql` : pydantic termine chaque erreur par `input_value=…`, et une
ligne de journal ne porte jamais de donnée personnelle (`security-audit` §11). Le schéma,
le champ et le type d'erreur restent.

Réglé sur les classes de BASE, donc une fois : tout schéma créé ENSUITE en hérite. C'est
pourquoi `app/__init__.py` charge ce module — le seul point que tout import de
l'application traverse avant de déclarer un schéma. `sqlmodel` et `pydantic_settings`, déjà
chargés par un appelant (Alembic), ont copié l'ancien réglage : ils le reçoivent aussi.

Le 422 d'une saisie refusée ne change pas : il rend à l'appelant ce qu'il a envoyé. La
réponse non conforme de FastAPI, elle, porte ses valeurs hors de pydantic :
`erreurs_globales.reponse_non_conforme` les retire par `sans_valeur`.

⚠️ Le message d'un validateur (`raise ValueError(f"…")`) est écrit par nous, et s'écrit
tel quel : il ne cite jamais une donnée personnelle.
🔒 `tests/test_erreurs_validation.py`, qui lit le réglage de chaque schéma de `app/`.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel


def _taire(classe: Any) -> None:
    classe.model_config["hide_input_in_errors"] = True


_taire(BaseModel)
for _module, _base in (("sqlmodel", "SQLModel"), ("pydantic_settings", "BaseSettings")):
    if _module in sys.modules:
        _taire(getattr(sys.modules[_module], _base))


def sans_valeur(erreurs: Sequence[Any]) -> None:
    """Retire de chaque erreur, sur place, ce qui vient de la donnée."""
    for erreur in erreurs:
        for cle in ("input", "ctx"):
            erreur.pop(cle, None)

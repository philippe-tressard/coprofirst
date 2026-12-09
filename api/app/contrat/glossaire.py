"""Le glossaire publié aux apps et au site, avec sa version (#3296).

Le glossaire vit dans `app/utils/glossaire.TERMES` ; ce module le publie dans
`api/app/contrat/glossaire.json`, joint à la release à côté de `constantes-clients.json`
(`scripts/ci/lib-contrat-version.sh`), et en fait la réponse de `GET /glossaire`
(`routers/langue`). Sa version se calcule par la même porte que celle des constantes
(`constantes_clients.juger_reference`) : un terme ajouté ou reformulé → mineure ; un
terme retiré → majeure, annoncé dans `RETRAITS_TERMES`, sinon refusé.

- `python scripts/ci/exporter_openapi.py --ecrire-constantes` écrit la référence, avec
  celle des constantes.
- 🔒 `tests/test_glossaire.py` : la référence est celle que le code produit.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from app.contrat.constantes_clients import ECRIRE, juger_reference
from app.utils.glossaire import TERMES

REFERENCE = Path(__file__).with_name("glossaire.json")
FORMAT = 1

#: Un terme retiré s'ANNONCE ici : clé → (ticket, raison). Une annonce inutile échoue.
RETRAITS_TERMES: dict[str, tuple[str, str]] = {}


def lire() -> dict:
    """Les termes, par clé triée, tels qu'ils se publient."""
    return {cle: dataclasses.asdict(TERMES[cle]) for cle in sorted(TERMES)}


def juger(ecrire: bool = False) -> list[str]:
    """Le contrôle et l'écriture de `glossaire.json` : les messages d'échec (vide = conforme)."""
    return juger_reference(
        REFERENCE,
        lire(),
        cle="termes",
        annonces=RETRAITS_TERMES,
        commande=ECRIRE,
        format_=FORMAT,
        ecrire=ecrire,
    )


def _servi() -> dict:
    """La référence telle qu'elle part — `GET /glossaire` ne recompose rien."""
    return json.loads(REFERENCE.read_text(encoding="utf-8")) if REFERENCE.exists() else {}


SERVI: dict = _servi()

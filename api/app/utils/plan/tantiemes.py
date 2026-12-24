"""Ce qu'un plan compare aux tantièmes : la clé, la surface qui compte, l'écart (#3931, #3932).

Une seule règle pour l'alerte « dessiné plus grand que ses tantièmes » (`controles`) et pour le
découpage proposé (`proposition`) : l'écart annoncé avant l'enregistrement est celui qu'on lira
après. Réservé à l'administration, car le plan ne montre de tantièmes à personne (spec, règle 3).

La clé de charges n'est écrite nulle part dans le code (`models/charges`) : on compare avec celle
qui donne une part à TOUS les lots comparés, et la plus large de celles-là.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Optional, Sequence, TypeVar

from sqlmodel import Session, select

from app.models.charges import QuotePartLot
from app.models.plan import NatureZone

Z = TypeVar("Z")

#: Par clé de charges, la part de chaque lot.
Parts = dict[int, dict[int, int]]

#: Combien vaut un mètre carré, selon ce qui prolonge le lot : une terrasse ne compte pas.
POIDS = {NatureZone.lot.value: 1.0, NatureZone.balcon.value: 0.5}
#: Au-delà, l'écart entre surface et tantièmes mérite un regard (15 %) — un point de départ,
#: à régler à l'usage (spec §4).
SEUIL_ECART = 0.15


def parts_de_charges(session: Session) -> Parts:
    """Par clé de charges, la part de chaque lot — sans les parts nulles."""
    parts: Parts = defaultdict(dict)
    for p in session.exec(select(QuotePartLot)).all():
        if p.numerateur > 0:
            parts[p.cle_id][p.lot_id] = p.numerateur
    return parts


def ensembles_de_lots(zones: Iterable[tuple[Z, Sequence[int]]]) -> list[tuple[list[int], list[Z]]]:
    """Les lots réunis par une même zone, et toutes les zones de cet ensemble."""
    ensembles: list[tuple[list[int], list[Z]]] = []
    for zone, membres in zones:
        if not membres:
            continue
        lots, siennes = list(membres), [zone]
        for e in [e for e in ensembles if set(e[0]) & set(membres)]:
            ensembles.remove(e)
            lots, siennes = lots + e[0], e[1] + siennes
        ensembles.append((list(dict.fromkeys(lots)), siennes))
    return ensembles


def ecarts(ensembles: Sequence[tuple[set[int], float]], parts: Parts) -> Optional[list[float]]:
    """L'écart de chaque ensemble de lots entre sa part de surface et sa part de tantièmes.

    0,2 : dessiné 20 % plus grand que ses tantièmes. `None` : aucune clé ne les compare tous."""
    ids = {lot for lots, _ in ensembles for lot in lots}
    communes = [cle for cle in parts.values() if ids <= cle.keys()]
    if not communes:
        return None
    cle = max(communes, key=len)
    total_surface = sum(surface for _, surface in ensembles)
    total_parts = sum(cle[i] for i in ids)
    return [
        surface / total_surface / (sum(cle[i] for i in lots) / total_parts) - 1
        for lots, surface in ensembles
    ]

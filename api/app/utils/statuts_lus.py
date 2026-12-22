"""Les statuts au titre desquels un compte LIT — le sien, et ceux qu'il hérite (#1303).

## Pourquoi

Arbitré le 25/09/2026 : **un aidant n'est pas un bailleur ; il hérite du droit
du copropriétaire qu'il aide**, occupant ou bailleur. `public_cible_visible`
décidait sur le seul `user.statut` : une actualité adressée aux
« Copropriétaires occupants » était invisible à l'aidant d'un occupant, alors
que l'aidé la lisait.

L'héritage passe par la délégation ACTIVE (`utils/delegations_actives`), et
par elle seule : un aidant sans délégation active ne lit qu'à son propre titre.
Il ne s'étend qu'au STATUT, jamais au rôle — aider un membre du conseil ne fait
pas lire ce que lit le conseil.

## Le cache

Celui de `utils/cache_relu`, comme `mes_batiments` : la règle d'accès est appelée
pour chaque objet d'une liste, et la délégation change rarement. `invalider_cache`
pour qui modifie une délégation.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.utils import cache_relu
from app.utils.valeurs import valeur

logger = logging.getLogger(__name__)

#: Le cache de LA copropriété servie, indexé par `user_id` (#1744, spec §4.5).
_CACHE = "statuts_lus"


def invalider_cache(user_id: Optional[int] = None) -> None:
    cache_relu.oublier(_CACHE, user_id)


def _herites(session, user_id: int) -> frozenset[str]:
    """Les statuts des personnes que ce compte aide, par ses délégations actives."""
    from app.models.core import Utilisateur
    from app.utils.delegations_actives import delegations_de_l_aidant

    return frozenset(
        str(valeur(m.statut))
        for d in delegations_de_l_aidant(session, user_id)
        if (m := session.get(Utilisateur, d.mandant_id)) is not None
        and m.actif
        and m.statut is not None
    )


def statuts_lus(user) -> frozenset[str]:
    """Son statut, plus — pour un aidant — ceux des personnes qu'il aide."""
    propre = str(valeur(getattr(user, "statut", None)) or "")
    statuts = frozenset({propre}) if propre else frozenset()
    user_id = getattr(user, "id", None)
    if propre != "aidant" or user_id is None:
        return statuts

    def _illisible(exc: Exception) -> None:
        #  Rien n'est gardé : la base reviendra. Sans héritage, l'aidant lit à son
        #  seul titre — le sens fermé, jamais l'ouvert.
        logger.error("Délégations de l'aidant %s illisibles (%s)", user_id, exc)

    return statuts | cache_relu.valeur(
        _CACHE,
        user_id,
        lambda session: _herites(session, user_id),
        repli=frozenset(),
        illisible=_illisible,
    )

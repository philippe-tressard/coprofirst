"""Qui lit les tantièmes d'un lot : la nature de son lien le dit (#2212)."""

from typing import Any

from app.utils.valeurs import valeur

#: Les liens à un lot qui en montrent les TANTIÈMES (#2212, spec `lots-et-perimetres.md`
#: §9). Arbitré le 24/10/2026 (coordination, sur délégation de Philippe du 17/10) :
#: le copropriétaire et qui le représente — le mandataire de gestion —, pas le
#: locataire, qui ne paie pas les charges de copropriété. Le conseil et
#: l'administration lisent le patrimoine entier par `/lots/admin/tous`.
LIENS_QUI_LISENT_LES_TANTIEMES = frozenset({"propriétaire", "bailleur", "mandataire"})


def lit_les_tantiemes(type_lien: Any) -> bool:
    """Ce lien à un lot en montre-t-il les tantièmes ?"""
    return str(valeur(type_lien) or "") in LIENS_QUI_LISENT_LES_TANTIEMES

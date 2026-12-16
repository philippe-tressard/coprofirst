"""La fréquence d'un contrat en une expression courte — « ↺ Mensuel », « ↺ 2×/an ».

## Pourquoi ici (#2507, 04/11/2026)

Elle se composait dans le front (`frequenceLabel`, `prestataires.ts`). L'app iOS ne
recopie aucune règle du site : elle ne montrait rien. Le serveur la SERT
(`ContratRead.frequence_libelle`), le site la lit (`standards/09` §8, règle 1).

⚠️ Une chaîne VIDE sans fréquence : l'appelant n'affiche alors pas de pastille,
plutôt qu'une pastille vide.

Dans la langue du lecteur (#3596) : « ↺ Mensuel » était servi au lecteur anglais, la
fréquence n'ayant pas de langue. Les gabarits vivent au catalogue (`messages_api`,
section `courriels`, comme les autres libellés à nombre du fil) ; le français est celui
d'avant, au caractère près.
"""

from __future__ import annotations

from typing import Optional

from app.utils import messages_api
from app.utils.langue import LANGUE_PAR_DEFAUT


def frequence_libelle(
    frequence_type: Optional[str],
    frequence_valeur: Optional[int],
    langue: str = LANGUE_PAR_DEFAUT,
) -> str:
    """« ↺ 3 sem. », « ↺ Mensuel », « ↺ 4×/an », « ↺ tous les 2 ans » — ou ``""``."""
    n = frequence_valeur or 0
    if frequence_type == "semaines":
        return messages_api.formuler("↺ {n} sem.", langue, "courriels", n=str(n))
    if frequence_type == "mois":
        return messages_api.formuler("↺ Mensuel", langue, "courriels")
    if frequence_type == "fois_par_an":
        return messages_api.formuler("↺ {n}×/an", langue, "courriels", n=str(n))
    if frequence_type == "ans":
        return messages_api.formuler_selon_nombre(
            "↺ tous les {n} an", "↺ tous les {n} ans", n, langue, "courriels"
        )
    return ""


__all__ = ["frequence_libelle"]

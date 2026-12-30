"""Les prix des badges dans la FAQ : une réponse les CITE, elle ne les recopie pas (#4370).

La réponse « Quel prix pour ces badges ? » portait les deux montants en toutes lettres : le jour
où un prix change dans l'administration, la FAQ aurait dit l'ancien. Une réponse écrit donc
`{prix_vigik}` ou `{prix_telecommande}`, et le prix réglé s'affiche à la lecture.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Optional

from app.utils import montants
from app.utils.types_acces import TYPES_ACCES

#: `{prix_vigik}` → `vigik`.
REPERES = {f"{{prix_{cle}}}": cle for cle in TYPES_ACCES}

#: Ce qui se lit quand personne n'a réglé le prix : la réponse reste vraie.
SANS_PRIX = "à demander au conseil syndical"

#: « 12€ », « 12,00 € », « 32€67 », « 32.67 euros ».
_MONTANT = re.compile(
    r"(?P<euros>\d{1,4})(?:[.,](?P<cts>\d{1,2}))?\s*(?:€|euros?\b)(?:(?P<apres>\d{2})\b)?", re.I
)
_NOMS = re.compile(r"(?P<vigik>vigik)|(?P<telecommande>t[ée]l[ée]commande)", re.I)


def cite_un_prix(texte: str) -> bool:
    """PURE."""
    return any(repere in texte for repere in REPERES)


def afficher(texte: str, prix: Mapping[str, Optional[int]]) -> str:
    """PURE. La réponse telle qu'elle se lit, chaque repère remplacé par le prix réglé."""
    for repere, cle in REPERES.items():
        centimes = prix.get(cle)
        lu = SANS_PRIX if centimes is None else montants.montant_fr(montants.en_euros(centimes))
        texte = texte.replace(repere, lu)
    return texte


def relever(texte: str) -> Optional[tuple[str, dict[str, int]]]:
    """PURE. La réponse avec ses repères, et les prix qu'elle portait ; `None` au moindre doute.

    Certain seulement si le texte porte exactement deux montants, et que le nom le plus proche
    avant l'un est « Vigik », avant l'autre « télécommande ».
    """
    trouves = list(_MONTANT.finditer(texte))
    if len(trouves) != len(TYPES_ACCES):
        return None
    prix: dict[str, int] = {}
    sortie, fin = [], 0
    for montant in trouves:
        noms = list(_NOMS.finditer(texte, 0, montant.start()))
        if not noms or noms[-1].lastgroup in prix:
            return None
        cle = str(noms[-1].lastgroup)
        centimes = (montant["cts"] or montant["apres"] or "").ljust(2, "0")
        prix[cle] = int(montant["euros"]) * 100 + int(centimes)
        sortie += [texte[fin : montant.start()], f"{{prix_{cle}}}"]
        fin = montant.end()
    return "".join([*sortie, texte[fin:]]), prix


__all__ = ["REPERES", "SANS_PRIX", "afficher", "cite_un_prix", "relever"]

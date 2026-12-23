"""Ce que disent les mentions d'un état descriptif — une cellule, une valeur (#2213).

Sorti d'`etat_descriptif` (#3959), qui lit le fichier et le contrôle : ici, une mention
écrite par l'acte ou par un classeur devient une nature, une désignation, un niveau ou une
lettre de bâtiment. Fonctions PURES.
"""

from __future__ import annotations

from typing import Optional

from app.models.copropriete import NatureLot
from app.utils.import_xlsx import etage_de_lot, normaliser

#: Mention de nature → `NatureLot`. Les abréviations sont celles des classeurs du
#: syndic (`import_xlsx.TYPE_*`) ; les mots, ceux d'un état descriptif.
_NATURES: dict[str, NatureLot] = {
    **{m: NatureLot.logement for m in ("LOGEMENT", "APPARTEMENT", "AP", "ST", "STUDIO")},
    **{f"T{n}": NatureLot.logement for n in range(1, 8)},
    **{m: NatureLot.commerce for m in ("COMMERCE", "LC", "BOUTIQUE", "LOCAL COMMERCIAL")},
    **{m: NatureLot.cave for m in ("CAVE", "CA")},
    **{m: NatureLot.parking for m in ("PARKING", "PS", "PLACE", "EMPLACEMENT", "BOX")},
    **{m: NatureLot.divers for m in ("DIVERS", "DIV", "LOCAL", "REMISE")},
}

#: Ce qu'une cellule de circulation écrit pour dire « accès direct ».
_ACCES_DIRECT = {"", "/", "-", "AUCUNE", "DIRECT", "ACCES DIRECT"}


def nature_de(brut: Optional[str]) -> Optional[NatureLot]:
    return _NATURES.get(normaliser(brut)) if brut else None


#: Ce qui dit la nature sans être le mot de l'acte (#3959) : les codes d'un classeur, et
#: les cinq natures elles-mêmes — l'assistant IA ne rend qu'elles (`etat_descriptif_ia`).
_SANS_DESIGNATION = frozenset(
    {normaliser(n.value) for n in NatureLot}
    | {"AP", "ST", "LC", "CA", "PS", "DIV"}
    | {f"T{n}" for n in range(1, 8)}
)


def designation_de(brut: Optional[str]) -> Optional[str]:
    """La mention du règlement telle qu'écrite ; `None` pour un code de classeur (« PS »)
    ou une simple nature (« cave »), qu'on ne montre pas comme un terme de l'acte (#3959)."""
    texte = (brut or "").strip()
    return None if not texte or normaliser(texte) in _SANS_DESIGNATION else texte


def niveau_de(brut: Optional[str]) -> Optional[int]:
    """« RDC », « 2SS », « -2 » → un entier ; `None` si illisible."""
    if not brut:
        return None
    mention = etage_de_lot(brut)
    if mention is not None:
        return mention
    try:
        return int(brut)
    except ValueError:
        return None


def lettre_de(brut: Optional[str]) -> Optional[str]:
    """La lettre d'un bâtiment telle qu'on la compare — `None` pour un accès direct."""
    texte = normaliser(brut)
    return None if texte in _ACCES_DIRECT else texte

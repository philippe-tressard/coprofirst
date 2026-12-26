"""Le type et le nom d'un lot en clair — « Appartement », « Appartement – T3 », « Parking 50 (lot 490) ».

## Pourquoi ici (#2507, 04/11/2026)

Ces libellés se composaient dans le front (`lotTypeLabel`, `lotTypeComplet` dans
`utils.ts`, `nomDuLot` dans `charges-lots.ts`). L'app iOS ne parle qu'au contrat
de l'API et ne recopie aucune règle du site : elle montrait « appartement » brut.
Une règle que deux clients affichent se calcule au serveur (`standards/09` §8,
règle 1) : l'API la SERT, champ par champ (`LotRead.libelle_type`…), et le site
la lit. 🔒 `npm run lint:regles-partagees`.

🔒 **Le nom d'un lot ne se compose qu'ici** (`nom_du_lot`, #3784) : le parc des accès le
formait lui-même (`batiments.libelle_lot`, retirée), sans langue et autrement — « Appartement
214 » là où la fiche disait « Logement 214 ». `test_nom_du_lot_source_unique.py` refuse sa
réapparition et toute chaîne qui pose le numéro d'un lot à côté de son type.

⚠️ Une valeur inconnue n'est pas remplacée par « — » : un type ajouté doit
s'afficher plutôt que disparaître. Elle est seulement mise en forme — soulignés en
espaces, initiale en majuscule (`local_commercial` → « Local commercial »). Seule
l'absence de type rend « — ».
"""

from __future__ import annotations

from collections.abc import Iterable

from app.utils.valeurs import valeur
from app.utils import messages_api
from app.utils.langue import LANGUE_PAR_DEFAUT

#: Les types que le règlement nomme autrement que par leur code.
#: Chaque type ET chaque nature (`TypeLot`, `NatureLot`) : un code absent retombe sur sa
#: forme lisible, qui n'a pas d'anglais (#3392).
_LIBELLES = {
    "appartement": "Appartement",
    "parking": "Parking",
    "cave": "Cave",
    "logement": "Logement",
    "commerce": "Commerce",
    "divers": "Divers",
    "box": "Box",
}

#: Ce que rend un lot sans type : un tiret, jamais une chaîne vide.
SANS_TYPE = "—"


def libelle_type_lot(code, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Appartement », « Parking », « Local commercial » — le type d'un lot en clair."""
    brut = str(valeur(code) or "")
    if not brut:
        return SANS_TYPE
    if brut in _LIBELLES:
        return messages_api.texte(_LIBELLES[brut], langue)
    lisible = brut.replace("_", " ")
    return lisible[:1].upper() + lisible[1:]


def nature_ou_type(lot) -> str:
    """La nature du règlement (`nature`), sinon le type du lot — ce qui NOMME le lot."""
    nature = getattr(lot, "nature", None)
    return str(valeur(nature) or valeur(getattr(lot, "type", None)) or "")


def est_box(lot) -> bool:
    """Une place dessinée avec une porte est un box : rien à saisir (#3992, `models/plan`)."""
    return nature_ou_type(lot) == "parking" and bool(getattr(lot, "box", False))


def nature_dite(lot) -> str:
    """Le code de ce qu'un lot EST pour qui le lit : `box`, sinon sa nature ou son type (#4022).

    Un box reste un `parking` au règlement (`Lot.nature`) ; ce code ne sert qu'à le dire et à le
    filtrer."""
    return "box" if est_box(lot) else nature_ou_type(lot)


def libelle_du_type(lot, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Appartement », « Cave », « Box » : le type d'un lot en clair."""
    return libelle_type_lot("box" if est_box(lot) else getattr(lot, "type", None), langue)


def libelle_type_complet(lot, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Appartement – T3 » : le type, et sa précision quand le lot en porte une."""
    base = libelle_du_type(lot, langue)
    precision = getattr(lot, "type_appartement", None)
    return f"{base} – {precision}" if precision else base


def _nom_sans_acte(lot, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Parking 50 », « Box 1 », « Logement 321 », « Cave » : le nom d'un lot, sans son numéro de l'acte.

    `nom_du_lot` le complète, et lui seul s'affiche : un lot porte le même nom partout, sur le
    plan de son étage aussi (#3999).
    """
    courant = (getattr(lot, "nom_courant", None) or "").strip()
    if courant:
        return courant
    nom = libelle_type_lot(nature_dite(lot), langue)
    porte = (getattr(lot, "numero_usage", None) or "").strip()
    return f"{nom} {porte}".rstrip()


def nom_du_lot(lot, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Parking 50 (lot 490) », « Box 1 (lot 443) », « Logement 321 (lot 312) » (#3975).

    D'abord ce qu'on lit sur place — la nature, puis la porte ou la place (`numero_usage`) —,
    ensuite le numéro de lot de l'acte, toujours nommé « lot » : « Parking 490 » faisait
    chercher un emplacement 490 à qui se gare au 50. Porte inconnue : elle ne se dit pas,
    et le numéro de lot ne prend jamais sa place.

    « Parking » ou « Box », plus « Place » : le nom dit si l'emplacement ferme (demande du
    24/12/2026, #4019).

    Un lot qui a un nom courant le porte à la place de la nature et de la porte : « Local à
    vélos (lot 12) » (#3959). C'est une saisie de la copropriété : elle ne se traduit pas.

    « lot » et son numéro sont liés par une espace insécable : dans une colonne étroite, la
    ligne se coupait entre les deux, « Logement 321 (lot » puis « 312) » (#3993).
    """
    numero = str(getattr(lot, "numero", None) or "").strip()
    acte = f" ({messages_api.texte('lot', langue)}\u00a0{numero})" if numero else ""
    return f"{_nom_sans_acte(lot, langue)}{acte}"


def noms_des_lots(lots: Iterable, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Logement 321 (lot 312), Parking 50 (lot 490) » : l'énumération d'un message."""
    return ", ".join(nom_du_lot(lot, langue=langue) for lot in lots)


__all__ = [
    "SANS_TYPE",
    "est_box",
    "libelle_du_type",
    "libelle_type_complet",
    "libelle_type_lot",
    "nature_dite",
    "nature_ou_type",
    "nom_du_lot",
    "noms_des_lots",
]

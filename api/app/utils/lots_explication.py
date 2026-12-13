"""La phrase qui explique ce qu'un lot emporte — écrite une fois, côté serveur (#2215).

« Cette place (SS 2) est desservie par Bât. 3 › Ascenseur et Bât. 3 › Escaliers.
Elle contribue aux charges Générales pour 8/10 000 et Ascenseur A pour 34/10 000. »

Un résident du bâtiment 1 qui paie l'ascenseur du bâtiment 3 doit pouvoir le lire
sans ouvrir le règlement (spec `lots-et-perimetres.md` §9). L'écran la rend telle
quelle : un gabarit recomposé dans une page divergerait de celui-ci au premier
accord oublié. L'application EXPLIQUE la charge ; elle ne la calcule pas.

## La langue (#3495)

La phrase se dit dans la langue du lecteur : chaque phrase est un gabarit entier de la
section `patrimoine` du catalogue (`messages_api.formuler`) — un par accord, le sujet
(« Cette place ») déclaré texte du code (`traduits`, table `textes`). En français, le
texte d'avant, au caractère près. Le NIVEAU se dit lui aussi dans la langue
(`etage_label`, « Basement 2 ») : la phrase entière étant anglaise, « SS 2 » y serait le
seul mot français. Ce que la copropriété a écrit — le libellé d'un nœud qui dessert, celui
d'une clé — reste tel quel, et les parts gardent la forme de `montant_fr` (espace fine
insécable entre les milliers, lisible dans les deux langues).
"""

from __future__ import annotations

from typing import Optional

from app.models.copropriete import NatureLot
from app.utils.etages import etage_label
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler, texte
from app.utils.montants import montant_fr

#: Le sujet de la phrase et son accord : (« Cette place », féminin ?). Le sujet est un
#: texte du code : son anglais vit dans la table `textes` du catalogue.
_SUJETS: dict[Optional[NatureLot], tuple[str, bool]] = {
    NatureLot.logement: ("Ce logement", False),
    NatureLot.commerce: ("Ce commerce", False),
    NatureLot.cave: ("Cette cave", True),
    NatureLot.parking: ("Cette place", True),
    NatureLot.divers: ("Ce lot", False),
    None: ("Ce lot", False),
}


def _liste(elements: list[str], langue: str) -> str:
    """« A », « A et B », « A, B et C » — la conjonction dans la langue (le gabarit de
    l'énumération du catalogue, que la pastille de lecture dit aussi)."""
    if len(elements) <= 1:
        return "".join(elements)
    return formuler(
        "{premier} et {suivant}",
        langue,
        "lectures",
        premier=", ".join(elements[:-1]),
        suivant=elements[-1],
    )


def _desserte(sujet: str, feminin: bool, etage: str, desserte: str, langue: str) -> str:
    """« Cette place (SS 2) est desservie par … » — un gabarit par accord."""
    if etage:
        return formuler(
            "{sujet} ({etage}) est desservie par {desserte}.",
            langue,
            "patrimoine",
            sujet=sujet,
            etage=etage,
            desserte=desserte,
        )
    if feminin:
        return formuler(
            "{sujet} est desservie par {desserte}.",
            langue,
            "patrimoine",
            sujet=sujet,
            desserte=desserte,
        )
    return formuler(
        "{sujet} est desservi par {desserte}.",
        langue,
        "patrimoine",
        sujet=sujet,
        desserte=desserte,
    )


def _contribution(
    sujet: str, feminin: bool, etage: str, apres_desserte: bool, parts: str, langue: str
) -> str:
    """« Elle contribue aux charges … » après la desserte, sinon le sujet en tête."""
    if apres_desserte:
        if feminin:
            return formuler(
                "Elle contribue aux charges {parts}.", langue, "patrimoine", parts=parts
            )
        return formuler("Il contribue aux charges {parts}.", langue, "patrimoine", parts=parts)
    if etage:
        return formuler(
            "{sujet} ({etage}) contribue aux charges {parts}.",
            langue,
            "patrimoine",
            sujet=sujet,
            etage=etage,
            parts=parts,
        )
    return formuler(
        "{sujet} contribue aux charges {parts}.", langue, "patrimoine", sujet=sujet, parts=parts
    )


def phrase(
    nature: Optional[NatureLot],
    etage: Optional[int],
    desservi_par: list[str],
    quotes: Optional[list[tuple[str, int, int]]],
    langue: str = LANGUE_PAR_DEFAUT,
) -> Optional[str]:
    """La phrase, dans la langue, ou `None` s'il n'y a rien à expliquer — fonction PURE.

    `desservi_par` : les libellés des nœuds de circulation ; `quotes` : les
    `(libellé, numérateur, dénominateur)` que le lecteur a le droit de voir, `None`
    sinon (la phrase s'arrête alors à la desserte).
    """
    francais, feminin = _SUJETS.get(nature, _SUJETS[None])
    sujet = texte(francais, langue)
    niveau = (
        etage_label(etage, langue=langue)
        if nature in (NatureLot.cave, NatureLot.parking) and etage is not None
        else ""
    )
    morceaux = []
    if desservi_par:
        morceaux.append(_desserte(sujet, feminin, niveau, _liste(desservi_par, langue), langue))
    if quotes:
        parts = [
            formuler(
                "{cle} pour {part}",
                langue,
                "patrimoine",
                cle=libelle,
                part=f"{montant_fr(n, '')}/{montant_fr(d, '')}",
            )
            for libelle, n, d in quotes
        ]
        morceaux.append(
            _contribution(sujet, feminin, niveau, bool(morceaux), _liste(parts, langue), langue)
        )
    return " ".join(morceaux) or None

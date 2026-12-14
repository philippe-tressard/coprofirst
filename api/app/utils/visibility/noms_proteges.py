"""Une citation ne montre un nom protégé qu'à l'administrateur (14/12/2026).

## La règle

Les textes que l'administration seule lit (`documents.CATEGORIES_ADMIN_SEUL`) nomment
des personnes. Ce qu'un avis en RECOPIE (une citation, sa rubrique) se sert à chaque
lecteur selon la même réserve que le document : entier à qui la franchit
(`documents.franchit_la_reserve`), les noms protégés remplacés par un jeton pour les
autres. La décision est celle du document, jamais une copie ; le masque est ici, et
nulle part ailleurs.

## Ce qui est un nom protégé

1. un nom de la liste que l'administration déclare
   (`utils/question_reglement/noms_declares`) — la source de vérité ; reconnu sans
   tenir compte de la casse, des accents, des espaces ni des traits d'union, et jamais
   à l'intérieur d'un mot ;
2. en complément, ce qui suit « Maître » ou « Me » quand cela commence par une
   majuscule : un nom de notaire, presque toujours. Une qualité d'`EXCLUSIONS_CIVILITE`
   (« d'œuvre », « d'ouvrage ») n'est pas un nom, mais le nom qui la suit en est un.

Un nom reconnu à tort n'est masqué que pour un lecteur qui n'a pas le texte entier :
l'erreur tombe du côté sûr.

Ce que l'assistant RÉDIGE d'après ces textes passe par le même masque
(`utils/question_reglement/redige`) : une réponse rédigée ne montre un nom protégé qu'à
l'administrateur.

🔒 `tests/test_noms_proteges.py`, `tests/test_question_reglement_noms.py`.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Callable, Iterable, Optional

from app.models.core import Utilisateur

from .documents import franchit_la_reserve

#: Le jeton qui remplace un nom — un texte du catalogue (`messages_api.texte`), servi
#: dans la langue du lecteur.
JETON_NOM_MASQUE = "[nom masqué]"

#: Les qualités que « Maître » précède sans nommer personne, avec la forme qui les a fait
#: déclarer. Une exclusion n'écarte que ses propres mots : le nom qui la suit (« MAÎTRE
#: D'OUVRAGE DUPONT », « Maître d'œuvre Martin ») est masqué comme après « Maître ».
#: Une exclusion qui ne sert plus se retire (`test_noms_proteges.py`).
EXCLUSIONS_CIVILITE: dict[str, str] = {
    "d'oeuvre": "« MAÎTRE D'ŒUVRE », un titre en capitales (14/12/2026)",
    "d'ouvrage": "« MAÎTRE D'OUVRAGE », un titre en capitales (14/12/2026)",
}

#: Moins de lettres ne désigne personne, et masquerait partout.
MIN_LETTRES = 2

_MAJ = "A-ZÀ-ÖØ-Þ"
_MOT = rf"[{_MAJ}][\w'’-]*"
_PARTICULE = r"(?:(?:de|du|des)\s+|d['’])"
#: Un mot élidé après la civilité (« d'œuvre », « D'OUVRAGE ») : une qualité exclue, ou
#: le début du nom.
_QUALITE = r"(?P<qualite>[dD]['’][^\W\d_]+)\s+"
_CIVILITE = re.compile(
    rf"\b(?:(?i:ma[iî]tre)|Me)\s+(?:{_QUALITE})?"
    rf"(?P<nom>{_MOT}(?:\s+{_PARTICULE}?{_MOT}){{0,3}})"
)
_LETTRES = re.compile(r"[^\W\d_]+")
_SEPARATEURS = r"[\s'.-]+"


def _plier(texte: str) -> str:
    """Le texte sans casse ni accents, caractère pour caractère : une position du
    résultat est celle de l'original."""
    sortie = []
    for c in texte:
        plie = unicodedata.normalize("NFD", c)[0].lower()
        sortie.append("'" if c == "’" else (plie if len(plie) == 1 else c))
    return "".join(sortie)


class MasqueNoms:
    """Le masque d'une lecture : la liste compilée une fois, appliquée à chaque texte."""

    def __init__(
        self,
        noms: Iterable[str],
        jeton: str,
        exclusions: dict[str, str] = EXCLUSIONS_CIVILITE,
    ):
        self.jeton = jeton
        self.exclusions = tuple(exclusions)
        motifs = []
        for nom in noms:
            mots = _LETTRES.findall(_plier(unicodedata.normalize("NFC", nom)))
            if sum(map(len, mots)) >= MIN_LETTRES:
                motifs.append(_SEPARATEURS.join(map(re.escape, mots)))
        self.declares = (
            re.compile(
                rf"(?<![^\W\d_])(?:{'|'.join(sorted(motifs, key=len, reverse=True))})(?![^\W\d_])"
            )
            if motifs
            else None
        )

    def _exclu(self, nom: str) -> bool:
        return _plier(nom).replace("œ", "oe").startswith(self.exclusions)

    def _zone(self, m: re.Match) -> Optional[tuple[int, int]]:
        """Ce qu'une civilité reconnue masque : le nom, sans la qualité exclue qui le
        précède ; une qualité inconnue fait partie du nom ; rien si le nom est exclu."""
        if m.group("qualite") is not None:
            debut = m.start("nom") if self._exclu(m.group("qualite")) else m.start("qualite")
            return debut, m.end("nom")
        return None if self._exclu(m.group("nom")) else m.span("nom")

    def __call__(self, texte: str) -> str:
        #  Un texte en forme décomposée (un Markdown venu d'un PDF) porte ses accents
        #  à part : recomposé d'abord, « Hélène » reste un mot.
        texte = unicodedata.normalize("NFC", texte)
        zones = [z for m in _CIVILITE.finditer(texte) if (z := self._zone(m)) is not None]
        if self.declares is not None:
            zones += [m.span() for m in self.declares.finditer(_plier(texte))]
        for debut, fin in sorted(_fusionner(zones), reverse=True):
            texte = texte[:debut] + self.jeton + texte[fin:]
        return texte


def _fusionner(zones: list[tuple[int, int]]) -> list[tuple[int, int]]:
    fusion: list[tuple[int, int]] = []
    for debut, fin in sorted(zones):
        if fusion and debut <= fusion[-1][1]:
            fusion[-1] = (fusion[-1][0], max(fin, fusion[-1][1]))
        else:
            fusion.append((debut, fin))
    return fusion


def reserve_lue_par(
    user: Optional[Utilisateur],
    codes_categories: str | Iterable[str],
    valeurs: dict[str, Optional[str]],
    masque: Callable[[str], str],
) -> dict[str, Optional[str]]:
    """Ce que ce lecteur lit de `valeurs`, tirées des textes de ces catégories : telles
    quelles s'il franchit la réserve de CHACUNE, masquées sinon. `user` à `None` : un
    lieu que tout le monde lit, toujours masqué."""
    codes = (codes_categories,) if isinstance(codes_categories, str) else codes_categories
    if user is not None and all(franchit_la_reserve(user, code) for code in codes):
        return valeurs
    return {cle: masque(v) if v else v for cle, v in valeurs.items()}


__all__ = [
    "EXCLUSIONS_CIVILITE",
    "JETON_NOM_MASQUE",
    "MIN_LETTRES",
    "MasqueNoms",
    "reserve_lue_par",
]

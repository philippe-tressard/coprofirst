"""Le lieu d'un contenu, SERVI avec lui — le badge 🔹 (#2505, généralisé par #2633).

Le site nommait le périmètre d'un contenu dans son front (`perimetreLabel`) ; l'app
iOS n'avait que les codes. Un schéma qui porte `perimetre_cible` mêle
`AvecPerimetreLibelle` : il sert `perimetre_libelle`, calculé par `perimetre_badge`
— VIDE pour le périmètre par défaut, que le badge tait. Le calcul vit au schéma :
vrai partout où il est rendu, sans qu'un appelant puisse l'oublier.

## Calculé à la LECTURE, jamais à la sérialisation (#3897)

Nommer un lieu lit l'arbre des périmètres, donc — quand son cache a vécu — la base. Or
un champ calculé s'évalue à la sérialisation, que FastAPI joue dans le fil de la boucle
même pour une route `def` : le 22/12/2026, c'est là que le site s'est figé
(`app/boucle`). `LieuxServis` calcule donc chaque lieu quand le schéma est LU — sa
validation, puis `dans_la_langue` —, dans le fil de la route, et le champ calculé ne
fait que le rendre. Un schéma qui sert un lieu le déclare dans `LIEUX`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar, Self

from pydantic import PrivateAttr, computed_field, model_validator

from app.schemas_libelles_langue import LibellesDansLaLangue

from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.perimetres.arbre import parse_json_perimetres
from app.utils.perimetres.libelles import perimetre_badge, perimetre_label

#: Ce qui nomme un lieu : ses codes et la langue du lecteur → le libellé.
Rendu = Callable[[list[str], str], str]

#: La marque d'un libellé que le dictionnaire reçu apportait déjà rendu.
_DEJA_RENDU = object()


def codes_de(perimetre) -> list[str]:
    """Les codes d'un périmètre, en liste ou en chaîne JSON — vide s'il manque."""
    if isinstance(perimetre, list):
        return perimetre
    return parse_json_perimetres(perimetre) if perimetre else []


def libelle_complet(perimetre, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Le lieu, MÊME par défaut — `perimetre_label`, vide sans périmètre ; `langue` ne
    change que le repli d'un nœud supprimé (#3528)."""
    codes = codes_de(perimetre)
    return perimetre_label(codes, langue) if codes else ""


class LieuxServis(LibellesDansLaLangue):
    """Les libellés de lieu d'un schéma de lecture, calculés quand il est LU (#3897).

    `LIEUX` dit, pour chaque champ servi, le champ qui porte les codes et ce qui les
    nomme. Le champ calculé du schéma rend `self._lieu("<champ servi>")`.

    ⚠️ **Un dictionnaire déjà rendu garde sa langue.** Une route qui passe sa réponse par la
    projection d'un appareil (`projeter_pour_l_appareil`) la rend en dictionnaires
    (`model_dump`) : FastAPI en refait le schéma, sans la langue posée, et le lieu
    retomberait sur le français. Le libellé déjà rendu que le dictionnaire apporte est donc
    gardé tel quel ; un objet de la base, qui n'en porte pas, est calculé.
    """

    LIEUX: ClassVar[dict[str, tuple[str, Rendu]]] = {}

    #: Champ servi → (ce dont le libellé a été calculé, le libellé).
    _lieux: dict[str, tuple[object, str]] = PrivateAttr(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def _nommer_les_lieux_a_la_lecture(cls, donnees, suite):
        lu = suite(donnees)
        if isinstance(donnees, dict):
            for champ_servi in cls.LIEUX:
                if isinstance(donnees.get(champ_servi), str):
                    lu._lieux[champ_servi] = (_DEJA_RENDU, donnees[champ_servi])
        lu._nommer_les_lieux()
        return lu

    def dans_la_langue(self, langue: str) -> Self:
        super().dans_la_langue(langue)
        self._nommer_les_lieux()
        return self

    def _nommer_les_lieux(self) -> None:
        for champ_servi in self.LIEUX:
            self._lieu(champ_servi)

    def _lieu(self, champ_servi: str) -> str:
        """Le libellé du lieu, tel que la lecture l'a calculé — recalculé seulement si
        les codes ou la langue ont changé depuis."""
        connu = self._lieux.get(champ_servi)
        if connu is not None and connu[0] is _DEJA_RENDU:
            return connu[1]
        champ_des_codes, nommer = self.LIEUX[champ_servi]
        codes = codes_de(getattr(self, champ_des_codes, None))
        calcule_de = (tuple(codes), self._langue)
        if connu is None or connu[0] != calcule_de:
            connu = (calcule_de, nommer(codes, self._langue))
            self._lieux[champ_servi] = connu
        return connu[1]


class AvecPerimetreLibelle(LieuxServis):
    """`perimetre_libelle` : le badge 🔹 du contenu (`perimetre_badge`), dans la langue que la
    lecture pose (`dans_la_langue`, #3534) — seul le repli d'un nœud supprimé en dépend."""

    LIEUX: ClassVar[dict[str, tuple[str, Rendu]]] = {
        "perimetre_libelle": ("perimetre_cible", perimetre_badge)
    }

    @computed_field  # type: ignore[prop-decorator]
    @property
    def perimetre_libelle(self) -> str:
        """« Bât. 2 › Toit » — `""` pour le périmètre par défaut, que le badge tait."""
        return self._lieu("perimetre_libelle")


__all__ = ["AvecPerimetreLibelle", "LieuxServis", "Rendu", "codes_de", "libelle_complet"]

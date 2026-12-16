"""Le lieu d'un contenu, SERVI avec lui — le badge 🔹 (#2505, généralisé par #2633).

Le site nommait le périmètre d'un contenu dans son front (`perimetreLabel`) ; l'app
iOS n'avait que les codes. Un schéma qui porte `perimetre_cible` mêle
`AvecPerimetreLibelle` : il sert `perimetre_libelle`, calculé par `perimetre_badge`
— VIDE pour le périmètre par défaut, que le badge tait. Le calcul vit au schéma :
vrai partout où il est rendu, sans qu'un appelant puisse l'oublier.
"""

from __future__ import annotations

from typing import Optional

from pydantic import PrivateAttr, computed_field, model_validator

from app.schemas_libelles_langue import LibellesDansLaLangue

from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.perimetres.arbre import parse_json_perimetres
from app.utils.perimetres.libelles import perimetre_badge, perimetre_label


def codes_de(perimetre) -> list[str]:
    """Les codes d'un périmètre, en liste ou en chaîne JSON — vide s'il manque."""
    if isinstance(perimetre, list):
        return perimetre
    return parse_json_perimetres(perimetre) if perimetre else []


class AvecPerimetreLibelle(LibellesDansLaLangue):
    """`perimetre_libelle` : le badge 🔹 du contenu (`perimetre_badge`), dans la langue que la
    lecture pose (`dans_la_langue`, #3534) — seul le repli d'un nœud supprimé en dépend.

    ⚠️ **Un dictionnaire déjà rendu garde sa langue.** Une route qui passe sa réponse par la
    projection d'un appareil (`projeter_pour_l_appareil`) la rend en dictionnaires
    (`model_dump`) : FastAPI en refait le schéma, sans la langue posée, et le lieu
    retomberait sur le français. Le libellé déjà rendu que le dictionnaire apporte est donc
    gardé tel quel ; un objet de la base, qui n'en porte pas, est calculé.
    """

    _libelle_rendu: Optional[str] = PrivateAttr(default=None)

    @model_validator(mode="wrap")
    @classmethod
    def _garder_le_libelle_rendu(cls, donnees, suite):
        lu = suite(donnees)
        if isinstance(donnees, dict) and isinstance(donnees.get("perimetre_libelle"), str):
            lu._libelle_rendu = donnees["perimetre_libelle"]
        return lu

    @computed_field  # type: ignore[prop-decorator]
    @property
    def perimetre_libelle(self) -> str:
        """« Bât. 2 › Toit » — `""` pour le périmètre par défaut, que le badge tait."""
        if self._libelle_rendu is not None:
            return self._libelle_rendu
        return perimetre_badge(codes_de(getattr(self, "perimetre_cible", None)), self._langue)


def libelle_complet(perimetre, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Le lieu, MÊME par défaut — `perimetre_label`, vide sans périmètre ; `langue` ne
    change que le repli d'un nœud supprimé (#3528)."""
    codes = codes_de(perimetre)
    return perimetre_label(codes, langue) if codes else ""


__all__ = ["AvecPerimetreLibelle", "codes_de", "libelle_complet"]

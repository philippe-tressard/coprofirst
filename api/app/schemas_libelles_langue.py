"""La langue où un schéma de lecture dit ses libellés CALCULÉS (#3389).

## Pourquoi

Un `computed_field` (`statut_libelle`, `nouveau_statut_libelle`, `etat_cible_libelle`…)
se calcule à la sérialisation, après la route : il ne voit pas la requête. Il appelait
donc `libelle_etat(statut)` sans langue, et le serveur servait l'état d'une affaire en
français au lecteur anglais (#3389), la traduction existant au catalogue.

## La règle

La lecture qui rend le schéma (`ticket_read`, `evol_read`, `pastilles_affaire`…) lui
donne la langue de la requête : `lu.dans_la_langue(langue_de_la_requete(request))`. Les
champs calculés la lisent (`self._langue`). C'est un attribut PRIVÉ : il ne paraît ni dans
la réponse ni au contrat, et suit l'instance jusqu'à la sérialisation — FastAPI ne recopie
pas une instance déjà du type déclaré (`test_etat_affaire_anglais.py` le prouve par HTTP).
Sans lui, le français : un schéma rendu hors de toute requête (un test, un aperçu interne).
"""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, PrivateAttr

from app.utils.langue import LANGUE_PAR_DEFAUT, langue_admise


class LibellesDansLaLangue(BaseModel):
    """Mêlé au schéma de lecture qui sert un libellé calculé dans la langue du lecteur."""

    _langue: str = PrivateAttr(default=LANGUE_PAR_DEFAUT)

    def dans_la_langue(self, langue: str) -> Self:
        """Le même schéma, ses libellés calculés dits dans `langue` (bornée à `LANGUES`)."""
        self._langue = langue_admise(langue)
        return self


__all__ = ["LibellesDansLaLangue"]

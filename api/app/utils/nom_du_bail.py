"""Ce bail saisi sans compte est-il celui de cette personne (#4456) ?

Le conseil ou le bailleur ont écrit un nom ; quelqu'un s'inscrit. La réponse est ICI, pour tous les
chemins qui lui donnent le bail (`locataire_du_bail.saisis_au_nom_de`, `rattachement_bailleur`) ou
qui disent qui loue (`second_locataire`) :

- `porte_ce_nom` : c'est elle — son nom de famille, et son prénom si le bail en dit un ;
- `est_son_bail` : c'est elle, ou quelqu'un de son nom de famille — le bail lui revient sans que le
  conseil ait à confirmer (`MEME_NOM_SUFFIT`).

Les champs se comparent un à un : le nom au nom, le prénom au prénom. Un nom composé s'écrit avec un
trait d'union ; deux mots séparés par une espace peuvent être un nom ET un prénom, et le conseil
répond. Un nom illisible à la comparaison n'est celui de personne.
"""

from __future__ import annotations

from typing import Optional

from app.models.bailleur import LocationBail
from app.utils.nom_valide import Nomme, nom_de
from app.utils.rapprochement_noms import (
    _split_name_candidates,
    meme_famille,
    mots_du_nom,
    nomme_la_personne,
    rien_que_son_nom,
)

#: Le même nom de famille dispense-t-il de la confirmation ? À `False`, le conseil confirme toujours.
MEME_NOM_SUFFIT = True


def du_meme_nom(compte: Nomme, famille: Optional[str]) -> bool:
    """Ce nom de famille est-il le sien, et cela suffit-il ?"""
    return MEME_NOM_SUFFIT and meme_famille(nom_de(compte)[0], famille)


def _le_dit(saisi: Optional[str], attendu: str) -> bool:
    """Ce champ ne dit-il que le sien — et dit-il quelque chose ?"""
    mots = mots_du_nom(saisi)
    return bool(mots) and (
        rien_que_son_nom(saisi, None, attendu) or "".join(mots) == "".join(mots_du_nom(attendu))
    )


def _un_seul_nom(saisi: str) -> bool:
    """« Leroy », « Martin-Leroy », « Mme Leroy » — pas « Durand Leroy »."""
    return sum(bool(mots_du_nom(mot)) for mot in saisi.split()) == 1


def porte_ce_nom(bail: LocationBail, compte: Nomme) -> bool:
    """Le nom saisi est-il celui de cette personne, inscrite sans qu'on ait lié son bail ?"""
    nom, prenom = nom_de(compte)
    if bail.locataire_prenom:
        return _le_dit(bail.locataire_nom, nom) and _le_dit(bail.locataire_prenom, prenom)
    return _le_dit(bail.locataire_nom, nom) or nomme_la_personne(bail.locataire_nom, nom, prenom)


def est_son_bail(bail: LocationBail, compte: Nomme) -> bool:
    """Ce bail lui revient-il sans que personne ait à confirmer ? Sans nom saisi, on n'en sait rien."""
    return porte_ce_nom(bail, compte) or any(
        du_meme_nom(compte, saisi) and (_un_seul_nom(saisi) or _le_dit(saisi, nom_de(compte)[0]))
        for saisi in _split_name_candidates(bail.locataire_nom)
    )


def bail_d_un_autre(compte: Nomme, bail: LocationBail) -> bool:
    """Le bail porte-t-il un nom qui n'est pas le sien ?"""
    return bool(bail.locataire_nom) and not est_son_bail(bail, compte)


__all__ = ["MEME_NOM_SUFFIT", "bail_d_un_autre", "du_meme_nom", "est_son_bail", "porte_ce_nom"]

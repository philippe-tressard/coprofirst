"""Ce bail saisi sans compte est-il celui de cette personne (#4456) ?

Le conseil ou le bailleur ont écrit un nom ; quelqu'un s'inscrit. La réponse est ICI, pour tous les
chemins qui lui donnent le bail (`locataire_du_bail.saisis_au_nom_de`, `rattachement_bailleur`) ou
qui disent qui loue (`second_locataire`) :

- `porte_ce_nom` : c'est elle — son nom de famille, et son prénom si le bail en dit un ;
- `dit_nom_et_prenom` : c'est elle, et le bail dit les deux — son nom seul peut être à un parent ;
- `est_son_bail` : c'est elle, ou quelqu'un de son nom de famille — le bail lui revient sans que le
  conseil ait à confirmer (`MEME_NOM_SUFFIT`) ;
- `dit_un_autre_prenom` : sous ce nom de famille, c'est quelqu'un d'autre — un parent.

Les champs se comparent un à un : le nom au nom, le prénom au prénom. Deux exceptions : les deux
champs saisis l'un à la place de l'autre — le nom en entier, le prénom à un second prénom près —, et
le prénom répété dans le champ du nom. Sous le même nom, en entier, le champ du prénom peut en dire
plus que le sien : un second à la suite (« Marc Antoine »), ou celui d'un autre (« Marc et Zoé »).

**Avec un prénom**, le champ du nom est un nom de famille, en un ou plusieurs mots. **Sans prénom**,
deux mots séparés par une espace peuvent être un nom ET un prénom : le conseil répond, sauf si le
bail dit exactement la personne. Une particule en tête (« de Durand ») ou un mot de foyer
(« Famille Durand ») ne sont pas un second nom. Ce qu'on ne sait pas lire n'est le nom de personne —
sauf le même, à la lettre : un alphabet que la comparaison ne connaît pas.
"""

from __future__ import annotations

import re
import unicodedata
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

#: Ce qu'on écrit devant un nom de famille, et qui n'en est pas un. Propres à la lecture d'un bail :
#: `rapprochement_noms` sert aussi à EFFACER un nom, où « Famille » doit rester un mot.
_DEVANT_UN_NOM = re.compile(r"^(famille|consorts|[ée]poux|melles?)\s+(?=\S)", re.IGNORECASE)
#: « La », « Le », « Du », « Van » sont aussi des noms de famille : ils ne s'écartent pas seuls.
_PARTICULE = re.compile(
    r"^(della|des|dos|das|d[e']\s*(la|le|l')|de|d'|d’|von)\s*(?=\S)", re.IGNORECASE
)
#: À eux seuls, ils ne rapprochent pas deux familles : « La » n'est pas « de La Tour ».
_LIAISONS = frozenset(
    "al ben bin d da das de del della der des di do dos du el l la le les van von".split()
)


def du_meme_nom(compte: Nomme, famille: Optional[str]) -> bool:
    """Ce nom de famille est-il le sien, et cela suffit-il ?"""
    sien = nom_de(compte)[0]
    if any(set(mots_du_nom(nom)) <= _LIAISONS for nom in (sien, famille)):
        return MEME_NOM_SUFFIT and _exactement(sien, famille)
    return MEME_NOM_SUFFIT and meme_famille(sien, famille)


def _a_la_lettre(un: Optional[str], autre: Optional[str]) -> bool:
    """Le même texte, casse et espaces mis à part — la seule égalité d'un alphabet que
    `_cle_de_nom` ne lit pas. Un tiret n'est pas un nom."""
    textes = [
        " ".join(unicodedata.normalize("NFKC", t or "").casefold().split()) for t in (un, autre)
    ]
    return textes[0] == textes[1] and any(c.isalpha() for c in textes[0])


def _le_dit(saisi: Optional[str], attendu: str) -> bool:
    """Ce champ ne dit-il que le sien — et dit-il quelque chose ?"""
    return _exactement(saisi, attendu) or bool(
        mots_du_nom(saisi) and rien_que_son_nom(saisi, None, attendu)
    )


def _exactement(saisi: Optional[str], attendu: Optional[str]) -> bool:
    """Tout le sien, rien d'autre. L'espace ne fait pas deux noms."""
    mots = "".join(mots_du_nom(saisi))
    return _a_la_lettre(saisi, attendu) or bool(mots and mots == "".join(mots_du_nom(attendu)))


def _meme_prenom(saisi: str, prenom: Optional[str]) -> bool:
    """Le même, ou le même suivi d'un second que l'autre ne dit pas."""
    un, autre = mots_du_nom(saisi), mots_du_nom(prenom)
    communs = min(len(un), len(autre))
    return _exactement(saisi, prenom) or bool(communs and un[:communs] == autre[:communs])


def _dit_le_prenom(saisi: str, prenom: Optional[str]) -> bool:
    """Le sien ouvre-t-il ce champ, ou ce qui suit « et » ? Un trait d'union ne sépare rien :
    « Marc-Antoine » n'est pas Marc."""
    return any(
        _exactement(" ".join(mots[:rang]), prenom)
        for mots in map(str.split, _split_name_candidates(saisi))
        for rang in range(1, len(mots) + 1)
    )


def _sans_ce_qui_precede(saisi: str) -> str:
    return _DEVANT_UN_NOM.sub("", saisi.strip())


def _un_seul_nom(saisi: str) -> bool:
    """« Leroy », « Martin-Leroy », « Mme Leroy », « de Leroy » — pas « Durand Leroy »."""
    mots = " ".join(mot for mot in saisi.split() if mots_du_nom(mot))
    return len(_PARTICULE.sub("", mots).split()) == 1


def _familles(bail: LocationBail, attendu: str) -> list[str]:
    """Les noms de famille que le bail dit sans ambiguïté — ou celui qu'on attend, tout entier."""
    prenoms = set(mots_du_nom(bail.locataire_prenom))
    dites = []
    for saisi in map(_sans_ce_qui_precede, _split_name_candidates(bail.locataire_nom)):
        #  « DURAND Martin », prénom « Martin » : le nom complet dans le champ du nom.
        reste = " ".join(
            m for m in saisi.split() if not mots_du_nom(m) or not set(mots_du_nom(m)) <= prenoms
        )
        famille = reste if mots_du_nom(reste) else saisi
        entier = bool(bail.locataire_prenom) and famille == saisi
        if entier or _un_seul_nom(famille) or _exactement(famille, attendu):
            dites.append(famille)
    return dites


def porte_ce_nom(bail: LocationBail, compte: Nomme) -> bool:
    """Le nom saisi est-il celui de cette personne, inscrite sans qu'on ait lié son bail ?"""
    nom, prenom = nom_de(compte)
    dit = _sans_ce_qui_precede(bail.locataire_nom or "")
    if not bail.locataire_prenom:
        seul = not set(mots_du_nom(dit)) <= _LIAISONS and _le_dit(dit, nom)
        return seul or _exactement(dit, nom) or nomme_la_personne(dit, nom, prenom)
    if _le_dit(bail.locataire_prenom, prenom):
        return _le_dit(dit, nom) or nomme_la_personne(dit, nom, prenom)
    if _dit_le_prenom(bail.locataire_prenom, prenom):
        return _exactement(dit, nom)
    return _meme_prenom(dit, prenom) and _exactement(bail.locataire_prenom, nom)


def dit_nom_et_prenom(bail: LocationBail, compte: Nomme) -> bool:
    """Le bail porte-t-il ce nom, prénom compris ? Aucun autre du même nom de famille, alors."""
    nom, prenom = nom_de(compte)
    return porte_ce_nom(bail, compte) and (
        bool(bail.locataire_prenom)
        or nomme_la_personne(_sans_ce_qui_precede(bail.locataire_nom or ""), nom, prenom)
    )


def dit_un_autre_prenom(bail: LocationBail, compte: Nomme) -> bool:
    """Le bail dit un prénom, et ce n'est pas le sien. Une initiale ou un prénom composé peuvent être
    à un autre : ils comptent ici."""
    dit, prenom = bail.locataire_prenom, nom_de(compte)[1]
    if not dit or porte_ce_nom(bail, compte):
        return False
    return not (_le_dit(dit, prenom) or _dit_le_prenom(dit, prenom))


def est_son_bail(bail: LocationBail, compte: Nomme) -> bool:
    """Ce bail lui revient-il sans que personne ait à confirmer ? Sans nom saisi, on n'en sait rien."""
    return porte_ce_nom(bail, compte) or any(
        du_meme_nom(compte, famille) for famille in _familles(bail, nom_de(compte)[0])
    )


def bail_d_un_autre(compte: Nomme, bail: LocationBail) -> bool:
    """Le bail porte-t-il un nom qui n'est pas le sien ?"""
    return bool(bail.locataire_nom) and not est_son_bail(bail, compte)


__all__ = [
    "MEME_NOM_SUFFIT",
    "bail_d_un_autre",
    "dit_nom_et_prenom",
    "dit_un_autre_prenom",
    "du_meme_nom",
    "est_son_bail",
    "porte_ce_nom",
]

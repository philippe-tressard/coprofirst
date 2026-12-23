"""Une valeur gardée en mémoire et RELUE en base quand elle a vécu (#3897).

## Pourquoi

Trois modules gardaient le même montage, écrit trois fois : l'arbre des périmètres
(`perimetres/arbre`), les bâtiments d'un compte (`mes_batiments`), les statuts qu'un
aidant hérite (`statuts_lus`) — une durée de vie de trente secondes, puis une seconde
session ouverte pour relire, quel que soit le fil et quoi que tienne déjà l'appelant.

Le 22/12/2026, cette relecture est partie du fil de la boucle, les quinze connexions
prises : la boucle a attendu trente secondes ce qu'elle seule pouvait faire rendre, et
l'échec n'étant pas retenu, chaque libellé suivant a recommencé (`app/boucle`).

## Les quatre règles, écrites une fois

1. **Jamais dans le fil de la boucle pendant qu'elle sert** : la dernière valeur lue y
   est rendue, même vieillie — cinq minutes au plus ; sinon le repli. Qui a besoin d'une
   valeur fraîche la lit avant, dans le fil de sa route.
2. **Un seul fil relit.** Pendant sa lecture, les autres gardent la valeur d'avant,
   cinq minutes au plus là aussi ; sans valeur (premier appel, cache oublié) ou trop
   vieille, ils attendent la sienne — pas chacun la leur, chacun avec sa connexion.
3. **Une attente bornée** (`database.attente_bornee`) : le fil qui relit tient souvent
   déjà la connexion de sa requête. Trois secondes, pas les trente du pool.
4. **Un échec se retient deux secondes** : le repli sans réessayer, pour que les
   cinquante éléments d'une liste ne paient pas cinquante attentes. Pas davantage —
   une valeur vide figée masquerait le rétablissement de la base. Et la valeur
   d'avant n'est plus rendue : un contrôle qui n'a pas pu se rejouer ne dit pas OK.

Le repli est celui de l'appelant, et c'est le sens FERMÉ : l'arbre vide rend les
contenus à périmètre invisibles des résidents, un compte sans lots lus ne garde que
son bâtiment de rattachement.

Par son module, jamais importée seule : `cache_relu.valeur(...)`.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Hashable
from typing import Any, TypeVar

from app import boucle, connexions_tenues, contexte

T = TypeVar("T")

#: Ce qu'une valeur vit avant d'être relue. Une écriture faite par l'application
#: oublie le cache sur-le-champ (`oublier`) ; ce délai rattrape ce qui change la base
#: sans passer par elle.
DUREE_DE_VIE = 30.0
#: L'âge au-delà duquel une valeur ne se rend plus, même au fil de la boucle (règle 1) :
#: une décision d'accès ne se prend pas sur une lecture sans âge.
AGE_MAXIMAL = 300.0
#: Ce qu'une relecture attend sa connexion (règle 3) : celle d'une seconde connexion
#: de requête, la même notion — un fil qui en tient souvent déjà une (#3899).
ATTENTE_DE_LA_CONNEXION = connexions_tenues.ATTENTE_SECONDE
#: Ce qu'un échec fait patienter avant le prochain essai (règle 4).
REPRISE_APRES_ECHEC = 2.0


class JamaisLue(RuntimeError):
    """La valeur est demandée dans le fil de la boucle, où elle ne se lit pas, et aucun
    fil ne l'a lue depuis `AGE_MAXIMAL`."""


class _Case:
    """Ce qu'on sait d'une valeur : `connue` — (valeur, instant de sa lecture), remplacée
    d'un bloc pour qu'un fil n'en lise jamais la moitié —, l'instant du dernier échec,
    et le verrou de qui relit."""

    __slots__ = ("connue", "echec", "verrou")

    def __init__(self) -> None:
        self.connue: tuple[Any, float] | None = None
        self.echec: float | None = None
        self.verrou = threading.Lock()

    def vient_d_echouer(self) -> bool:
        return self.echec is not None and time.monotonic() - self.echec < REPRISE_APRES_ECHEC


def _lue_depuis_moins_de(connue: tuple[Any, float] | None, secondes: float) -> bool:
    return connue is not None and time.monotonic() - connue[1] < secondes


def valeur(
    nom: str,
    cle: Hashable,
    relire: Callable[[Any], T],
    *,
    repli: T,
    illisible: Callable[[Exception], None],
) -> T:
    """La valeur `cle` du cache `nom` de la copropriété servie, relue par `relire(session)`.

    `relire` rend une valeur DÉTACHÉE de la session (des types simples, immuables de
    préférence). Si elle ne peut pas être lue : `illisible(erreur)` — le journal de
    l'appelant, qui sait ce que le repli coûte — puis `repli`.
    """
    #  Demandé d'abord, valeur fraîche ou non : la suite de tests relève TOUTE
    #  consultation venue du fil de la boucle, pas seulement celle qui aurait relu.
    au_fil_de_la_boucle = boucle.retient_le_service()
    cases: dict[Hashable, _Case] = contexte.etat(nom)
    case = cases.get(cle)
    if case is None:
        case = cases.setdefault(cle, _Case())
    connue = case.connue
    if _lue_depuis_moins_de(connue, DUREE_DE_VIE):
        return connue[0]  # type: ignore[index]
    if au_fil_de_la_boucle:
        if _lue_depuis_moins_de(connue, AGE_MAXIMAL):
            return connue[0]  # type: ignore[index]
        if not case.vient_d_echouer():  # sinon l'échec est déjà au journal
            illisible(JamaisLue("demandée dans le fil de la boucle, où elle ne se lit pas"))
        return repli
    #  Une valeur vieillie se rend pendant qu'un autre fil la relit — tant qu'elle a
    #  moins d'`AGE_MAXIMAL` ; sans valeur, ou trop vieille, on attend la sienne.
    if not case.verrou.acquire(blocking=not _lue_depuis_moins_de(connue, AGE_MAXIMAL)):
        return connue[0]  # type: ignore[index]
    try:
        connue = case.connue
        if _lue_depuis_moins_de(connue, DUREE_DE_VIE):
            return connue[0]  # type: ignore[index]
        if case.vient_d_echouer():
            return repli
        #  Import différé : `database` construit le moteur à son chargement, et ce
        #  module est importé très tôt (par l'arbre des périmètres).
        from app import database

        try:
            with database.attente_bornee(ATTENTE_DE_LA_CONNEXION):
                with contexte.nouvelle_session() as session:
                    lu = relire(session)
        except Exception as exc:  # noqa: BLE001 — base indisponible : le repli de l'appelant
            case.connue, case.echec = None, time.monotonic()
            illisible(exc)
            return repli
        case.connue, case.echec = (lu, time.monotonic()), None
        return lu
    finally:
        case.verrou.release()


def oublier(nom: str, cle: Hashable | None = None) -> None:
    """Après une écriture : la valeur `cle` du cache `nom` — ou toutes — sera relue.

    La case est RETIRÉE, pas vidée : une lecture partie avant l'écriture range son
    résultat dans une case que plus personne ne lit.
    """
    cases = contexte.etat(nom)
    if cle is None:
        cases.clear()
    else:
        cases.pop(cle, None)


__all__ = ["DUREE_DE_VIE", "JamaisLue", "oublier", "valeur"]

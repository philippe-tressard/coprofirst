"""Juger une durée sans juger la machine (#4091).

Une durée courte comparée à un seuil absolu juge aussi ce qui tourne à côté : le
25/12/2026, une pause de 1,3 s du processus entier a fait dire « la boucle s'est arrêtée »
à un test qui n'avait rien vu de tel. Deux mesures, qu'une machine lente ou en pause ne
fait pas mentir :

- **`boucle_ecoutee`** : combien de temps la boucle d'événements s'est tue PENDANT QUE le
  processus avançait. Un fil témoin bat à côté d'elle ; quand il se tait aussi, c'est la
  machine, ou le ramasse-miettes, et ce temps ne compte pas ;
- **`croissance`**, **`exiger_lineaire`** : le coût d'une grande entrée rapporté à celui
  d'une petite, en temps de calcul du fil. « En temps linéaire » se juge là, jamais en
  secondes.

🔒 `test_durees_absolues.py` refuse un test qui compare une durée à quelques secondes.
"""

from __future__ import annotations

import asyncio
import sys
import threading
import time
import traceback
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from itertools import pairwise

#: Le pas des deux battements.
PAS = 0.01
#: Ce qu'un silence du témoin compte au plus : au-delà, c'est tout le processus qui
#: s'est arrêté. Dix pas : sur une machine chargée, un témoin en retard compte encore.
SILENCE_COMPTE = 0.1
#: À partir de quel silence de la boucle sa pile se relève, puis à chaque doublement.
SILENCE_A_DECRIRE = 0.2
#: Les cadres de chaque pile : ceux du pool et de la session cachent l'appelant qui attend.
CADRES = 20


def arret_net(debut: float, fin: float, temoin: Iterable[float]) -> float:
    """PURE : ce que la boucle, muette de `debut` à `fin`, a laissé passer de temps UTILE.

    Le temps entre deux battements du témoin compte pour `SILENCE_COMPTE` au plus. Une
    pause du processus HORS de la fenêtre n'excuse donc rien.
    """
    bornes = [debut, *(t for t in temoin if debut < t < fin), fin]
    return sum(min(apres - avant, SILENCE_COMPTE) for avant, apres in pairwise(bornes))


@dataclass
class Arret:
    utile: float
    brut: float
    #: Ce que faisait son fil, relevé plusieurs fois pendant CET arrêt, dans l'ordre.
    piles: list[str]

    def __str__(self) -> str:
        distinctes = list(dict.fromkeys(self.piles))
        return (
            f"boucle muette {self.brut:.2f} s, dont {self.utile:.2f} s pendant que le processus "
            "avançait. Piles relevées dans son fil :\n" + ("\n".join(distinctes) or "  (aucune)")
        )


@dataclass
class Ecoute:
    """Les instants où la boucle, et le témoin, ont battu."""

    boucle: list[float] = field(default_factory=list)
    temoin: list[float] = field(default_factory=list)
    #: (dernier battement de la boucle, pile de son fil) : le battement dit de quel silence.
    releves: list[tuple[float, str]] = field(default_factory=list)

    def pire_arret(self) -> Arret:
        """Le plus long arrêt NET, et les piles relevées pendant lui.

        TOUTES, pas la dernière : l'attente finie, la boucle sert encore ce qui était prêt
        avant de battre. Sur une machine lente, la dernière pile tombe dans cette suite et
        ne montre plus qui a attendu (#4274). Un témoin muet ne vaut pas « aucun arrêt » :
        il échoue.
        """
        assert len(self.temoin) > 1, "le fil témoin n'a pas battu : rien n'a été mesuré"
        net, brut, debut = max(
            (arret_net(avant, apres, self.temoin), apres - avant, avant)
            for avant, apres in pairwise(self.boucle)
        )
        return Arret(net, brut, [pile for depuis, pile in self.releves if depuis == debut])


@asynccontextmanager
async def boucle_ecoutee() -> AsyncIterator[Ecoute]:
    """Écoute la boucle courante le temps du bloc."""
    ecoute = Ecoute()
    fil_de_la_boucle, fini = threading.get_ident(), threading.Event()

    async def battre() -> None:
        while True:
            await asyncio.sleep(PAS)
            ecoute.boucle.append(time.monotonic())

    def temoigner() -> None:
        a_decrire, depuis = SILENCE_A_DECRIRE, None
        fin = False
        while not fin:
            fin = fini.wait(PAS)  # un dernier battement à la sortie : il a tenu jusqu'au bout
            maintenant = time.monotonic()
            ecoute.temoin.append(maintenant)
            if not ecoute.boucle:
                continue
            dernier = ecoute.boucle[-1]
            if dernier != depuis:  # un autre silence : ses piles se relèvent aussi
                a_decrire, depuis = SILENCE_A_DECRIRE, dernier
            silence = maintenant - depuis
            if silence >= a_decrire:
                cadre = sys._current_frames().get(fil_de_la_boucle)
                ecoute.releves.append((depuis, "".join(traceback.format_stack(cadre)[-CADRES:])))
                a_decrire = 2 * silence  # sans la relever à chaque pas

    temoin = threading.Thread(target=temoigner, name="temoin-de-la-boucle", daemon=True)
    temoin.start()
    while not ecoute.temoin:  # rien ne se mesure avant son premier battement
        await asyncio.sleep(PAS)
    ecoute.boucle.append(time.monotonic())
    battement = asyncio.create_task(battre())
    try:
        yield ecoute
    finally:
        ecoute.boucle.append(time.monotonic())  # un arrêt en cours à la sortie compte
        battement.cancel()
        fini.set()
        temoin.join()


#: Un coût linéaire quadruple avec la taille, un coût quadratique fait seize fois plus.
#: Mesuré le 28/12/2026 au poste (12 cœurs), avec 0, 12 et 30 processus voisins, les
#: `TOURS_AVANT_ECHEC` tours joués — ce qui décide d'un rouge : linéaire 5,0 au plus (240
#: mesures), quadratique 12,4 au moins (240 mesures). 8 est au milieu, en rapport (#4282).
FACTEUR_LINEAIRE = 4
CROISSANCE_ADMISE = 8
#: Combien de tours avant de croire une mesure, puis avant de faire échouer un test.
TOURS = 5
TOURS_AVANT_ECHEC = 60
#: Le temps de calcul (s) au-delà duquel on n'insiste plus, les premiers tours faits.
CALCUL_AVANT_ECHEC = 1.0


def croissance(geste: Callable[[int], object], petite: int, grande: int) -> float:
    """Combien de fois `geste(grande)` coûte `geste(petite)`, en temps de calcul du fil.

    Le temps de CALCUL (`thread_time`) ne compte ni l'attente d'un cœur ni les autres
    processus, mais un voisin sur le même cœur le ralentit. Chaque taille garde donc son
    moindre coût, mesuré par des fenêtres de MÊME DURÉE, à tour de rôle : la petite se répète
    autant de fois qu'il faut pour durer autant que la grande. Mesurée seule, elle tenait dans
    un répit trop court pour la grande, et un coût linéaire paraissait doubler (#4282).

    Au-delà de `CROISSANCE_ADMISE`, les tours continuent avant de conclure (#4230) : le bruit
    ne fait qu'ajouter du temps, donc il s'efface, et un coût quadratique reste seize fois
    plus fort à chaque tour.
    """

    def cout(taille: int, fois: int = 1) -> float:
        debut = time.thread_time()
        for _ in range(fois):
            geste(taille)
        return max(time.thread_time() - debut, 1e-9)

    #  Un premier passage, cache froid, ne sert qu'à régler la durée des fenêtres.
    fois = max(1, round(cout(grande) / cout(petite)))
    moindre_grande = moindre_petite = float("inf")
    calcul, tour = 0.0, 0
    while True:
        tour += 1
        longue, courtes = cout(grande), cout(petite, fois)
        moindre_grande = min(moindre_grande, longue)
        moindre_petite = min(moindre_petite, courtes / fois)
        facteur = moindre_grande / max(moindre_petite, 1e-6)
        calcul += longue + courtes
        if tour >= TOURS and (
            facteur < CROISSANCE_ADMISE or tour >= TOURS_AVANT_ECHEC or calcul > CALCUL_AVANT_ECHEC
        ):
            return facteur
        fois = max(1, round(facteur))


def exiger_lineaire(geste: Callable[[int], object], petite: int) -> None:
    """`geste(n)` se lit en temps linéaire : quatre fois plus long, pas seize."""
    facteur = croissance(geste, petite, FACTEUR_LINEAIRE * petite)
    assert facteur < CROISSANCE_ADMISE, (
        f"une entrée {FACTEUR_LINEAIRE} fois plus longue coûte {facteur:.0f} fois plus : "
        "le temps n'est pas linéaire"
    )

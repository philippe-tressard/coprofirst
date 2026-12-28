"""Les deux mesures d'`aides_durees` disent vrai — sur une machine lente aussi (#4091).

Un contrôle qui excuse tout ne garde rien : chaque cas a son inverse. La boucle qui attend
pendant que le processus avance se voit ; le processus arrêté ne l'accuse pas ; une pause
AILLEURS n'excuse pas un arrêt.
"""

from __future__ import annotations

import asyncio
import re
import time
from types import SimpleNamespace

import pytest

from tests import aides_durees
from tests.aides_durees import (
    CROISSANCE_ADMISE,
    SILENCE_COMPTE,
    Ecoute,
    boucle_ecoutee,
    croissance,
    exiger_lineaire,
)


def _pas(debut: float, fin: float, pas: float = 0.01) -> list[float]:
    """Un battement régulier de `debut` à `fin`."""
    return [debut + i * pas for i in range(round((fin - debut) / pas) + 1)]


@pytest.mark.parametrize(
    "boucle, temoin, net",
    [
        pytest.param([0, 2.0], _pas(0, 2), 2.0, id="la boucle attend, le témoin bat"),
        pytest.param([0, 1.3], [0, 1.3], SILENCE_COMPTE, id="tout le processus s'arrête"),
        pytest.param(
            [0, 2.0, *_pas(2, 5), 6.3],
            [*_pas(0, 5), 6.3],
            2.0,
            id="une pause ailleurs n'excuse pas l'arrêt",
        ),
        pytest.param(
            [0, 3.3],
            [*_pas(0, 1), *_pas(2.3, 3.3)],
            2.0 + SILENCE_COMPTE,
            id="une pause pendant l'arrêt n'en retire que la sienne",
        ),
        pytest.param([0, 2.0], _pas(0, 2, 0.05), 2.0, id="un témoin en retard compte encore"),
    ],
)
def test_l_arret_net_ne_compte_que_le_temps_du_processus(boucle, temoin, net):
    assert Ecoute(boucle=boucle, temoin=temoin).pire_arret().utile == pytest.approx(net, abs=0.02)


def test_un_temoin_muet_n_est_pas_un_vert():
    with pytest.raises(AssertionError, match="rien n'a été mesuré"):
        Ecoute(boucle=[0.0, 2.0]).pire_arret()


def _attendre_ici(ecoute: Ecoute, battements: int) -> None:
    """Retient le fil de la boucle jusqu'à ce que le témoin ait battu tant de fois."""
    but = len(ecoute.temoin) + battements
    while len(ecoute.temoin) < but:
        time.sleep(0.01)


def test_une_boucle_retenue_se_voit_et_dit_ou():
    """Sans durée : quarante battements du témoin, dix millisecondes au moins chacun."""

    async def servir():
        async with boucle_ecoutee() as ecoute:
            await asyncio.sleep(0.03)
            _attendre_ici(ecoute, 40)
        return ecoute.pire_arret()

    arret = asyncio.run(servir())
    assert arret.utile >= 0.39
    assert "_attendre_ici" in str(arret)


def _attendre_un_releve(ecoute: Ecoute) -> None:
    """Retient le fil de la boucle jusqu'à ce que sa pile soit relevée encore une fois."""
    deja = len(ecoute.releves)
    for _ in range(3_000):
        if len(ecoute.releves) > deja:
            return
        time.sleep(0.01)
    raise AssertionError("aucune pile relevée : le témoin ne décrit plus l'arrêt")


def _la_suite(ecoute: Ecoute) -> None:
    _attendre_un_releve(ecoute)


def test_un_arret_garde_ses_piles_meme_quand_une_autre_attente_le_suit():
    """🔴 Le faux rouge du 28/12/2026 (#4274) : l'attente finie, la boucle continue sans
    battre, et la dernière pile ne montre plus que cette suite."""

    async def servir():
        async with boucle_ecoutee() as ecoute:
            await asyncio.sleep(0.03)
            _attendre_un_releve(ecoute)
            _la_suite(ecoute)
        return ecoute.pire_arret()

    #  « Une des piles », jamais leur nombre ni leur rang : une pause en ajoute (#4091).
    piles = asyncio.run(servir()).piles
    assert any("_attendre_un_releve" in p and "_la_suite" not in p for p in piles), piles
    assert any("_la_suite" in p for p in piles), piles


def test_les_piles_d_un_autre_silence_n_accusent_pas_le_plus_long():
    """Sans quoi l'appelant cherché se trouverait dans un arrêt qui n'est pas le sien."""
    ecoute = Ecoute(
        boucle=[0.0, 1.0, 3.0],
        temoin=_pas(0, 3),
        releves=[(0.0, "le court"), (1.0, "le long"), (1.0, "sa suite")],
    )
    assert ecoute.pire_arret().piles == ["le long", "sa suite"]


def test_chaque_silence_releve_ses_piles():
    """Un premier silence, fût-il long, ne prive pas le suivant des siennes : relevé à 0,2,
    0,4 puis 0,8 s, il repoussait à 1,6 s le premier relevé du suivant."""

    async def servir():
        async with boucle_ecoutee() as ecoute:
            await asyncio.sleep(0.03)
            for _ in range(3):
                _attendre_un_releve(ecoute)
            await asyncio.sleep(0.03)
            avant = len(ecoute.releves)
            #  Soixante battements : 0,6 s au moins, bien au-delà du premier relevé dû. Une
            #  pause allonge le silence, elle ne retire aucun relevé.
            _attendre_ici(ecoute, 60)
            return ecoute.releves[avant:]

    assert any("_attendre_ici" in pile for _, pile in asyncio.run(servir()))


def test_le_processus_arrete_n_accuse_pas_la_boucle():
    """🔴 Le faux rouge du 25/12/2026 : un appel qui tient le verrou de Python arrête la
    boucle ET le témoin, comme un passage du ramasse-miettes."""

    async def servir():
        async with boucle_ecoutee() as ecoute:
            await asyncio.sleep(0.03)
            sum(range(60_000_000))
            await asyncio.sleep(0.03)
        return ecoute.pire_arret()

    arret = asyncio.run(servir())
    assert arret.utile < arret.brut / 2, arret


def test_un_motif_quadratique_se_voit():
    """🔴 Le motif d'avant #2882 : sans `>`, il relit la saisie depuis chaque `<`."""
    motif = re.compile(r"<[^>]*>")
    with pytest.raises(AssertionError, match="n'est pas linéaire"):
        exiger_lineaire(lambda n: motif.sub(" ", "<" * n), 1_000)


def test_un_cout_constant_ne_croit_pas():
    assert croissance(lambda _n: sum(range(20_000)), 1, 1_000) < CROISSANCE_ADMISE


@pytest.fixture
def geste_simule(monkeypatch):
    """Un geste au coût écrit d'avance, sur une horloge simulée : aucune machine n'y joue.

    `cout(taille, instant, depuis)` rend des secondes : l'heure où le geste commence, et le
    temps écoulé depuis le début de la mesure en cours.
    """

    def preparer(cout):
        horloge, lue = [0.0], [0.0]

        def lire() -> float:
            lue[0] = horloge[0]
            return horloge[0]

        def geste(taille: int) -> None:
            horloge[0] += cout(taille, horloge[0], horloge[0] - lue[0])

        monkeypatch.setattr("tests.aides_durees.time", SimpleNamespace(thread_time=lire))
        return geste

    return preparer


#: Un voisin occupe le cœur et ralentit tout, sauf un répit d'une milliseconde.
REPIT, RALENTI = 0.001, 2.6


def _avec_un_voisin(travail: float, depuis: float) -> float:
    """Le temps que prend `travail` (s), la mesure ayant commencé avec le répit.

    C'est ce que garde le moindre de nombreux essais : le plus favorable, sans hasard.
    """
    vite = min(travail, max(REPIT - depuis, 0))
    return vite + (travail - vite) * RALENTI


def _mesure_d_avant(geste, petite: int, grande: int) -> float:
    """La mesure jusqu'au 28/12/2026 : vingt fois la grande, puis vingt fois la petite SEULE."""
    moindres = dict.fromkeys((grande, petite), float("inf"))
    for taille in (grande, petite) * 3:
        for _ in range(20):
            debut = aides_durees.time.thread_time()
            geste(taille)
            moindres[taille] = min(moindres[taille], aides_durees.time.thread_time() - debut)
    return moindres[grande] / moindres[petite]


def test_un_voisin_sur_le_meme_coeur_faisait_echouer_un_cout_lineaire(geste_simule):
    """🔴 Le faux rouge du 28/12/2026 (#4282) : « 4 fois plus longue, 8 fois plus », trois
    mesures de suite, sur une lecture linéaire. La petite tenait dans un répit du voisin."""
    geste = geste_simule(lambda n, _instant, depuis: _avec_un_voisin(n * 0.8e-6, depuis))
    assert _mesure_d_avant(geste, 1_000, 4_000) >= CROISSANCE_ADMISE
    exiger_lineaire(geste, 1_000)


#: De la petite qui tient cinq fois dans le répit à celle qui dure cinq fois plus que lui.
DUREES_DE_LA_PETITE = [0.0002, 0.0004, 0.0006, 0.0008, 0.00095, 0.001, 0.002, 0.005]


@pytest.mark.parametrize("duree", DUREES_DE_LA_PETITE)
def test_un_voisin_ne_change_aucun_verdict(geste_simule, duree):
    """Ni l'un ni l'autre n'approche du seuil : quatre d'un côté, seize de l'autre."""
    lineaire = geste_simule(lambda n, _instant, depuis: _avec_un_voisin(duree * n / 1_000, depuis))
    assert croissance(lineaire, 1_000, 4_000) < 0.75 * CROISSANCE_ADMISE
    quadratique = geste_simule(
        lambda n, _instant, depuis: _avec_un_voisin(duree * (n / 1_000) ** 2, depuis)
    )
    assert croissance(quadratique, 1_000, 4_000) > 1.5 * CROISSANCE_ADMISE


def test_un_bruit_passager_ne_fait_pas_echouer_un_cout_lineaire(geste_simule):
    """Le faux rouge du 27/12/2026 (#4230) : une machine lente le temps des premiers tours."""
    geste = geste_simule(
        lambda n, instant, _depuis: n * 1e-6 * (2.25 if n == 4_000 and instant < 0.1 else 1)
    )
    exiger_lineaire(geste, 1_000)


def test_un_cout_quadratique_echoue_a_chaque_tour(geste_simule):
    geste = geste_simule(lambda n, _instant, _depuis: n * n * 1e-9)
    with pytest.raises(AssertionError, match="coûte 16 fois plus"):
        exiger_lineaire(geste, 1_000)

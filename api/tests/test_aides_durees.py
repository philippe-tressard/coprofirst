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

from tests.aides_durees import (
    CROISSANCE_ADMISE,
    MESURES_AVANT_ECHEC,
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

    `cout(taille, passage)` rend des secondes ; `passage` compte les mesures de cette taille.
    """

    def preparer(cout):
        horloge, passages, derniere = [0.0], {}, [None]
        monkeypatch.setattr(
            "tests.aides_durees.time", SimpleNamespace(thread_time=lambda: horloge[0])
        )

        def geste(taille: int) -> None:
            if derniere[0] != taille:
                passages[taille] = passages.get(taille, 0) + 1
                derniere[0] = taille
            horloge[0] += cout(taille, passages[taille])

        return geste, passages

    return preparer


def test_un_bruit_passager_ne_fait_pas_echouer_un_cout_lineaire(geste_simule):
    """🔴 Le faux rouge du 27/12/2026 : « 4 fois plus longue, 9 fois plus » sur un geste
    linéaire de moins d'une milliseconde."""
    geste, passages = geste_simule(
        lambda n, passage: n * 1e-6 * (2.25 if n == 4_000 and passage == 1 else 1)
    )
    exiger_lineaire(geste, 1_000)
    assert passages == {4_000: 2, 1_000: 2}


def test_un_cout_quadratique_echoue_a_chaque_mesure(geste_simule):
    geste, passages = geste_simule(lambda n, _passage: n * n * 1e-9)
    with pytest.raises(AssertionError, match="coûte 16 fois plus"):
        exiger_lineaire(geste, 1_000)
    assert passages == {4_000: MESURES_AVANT_ECHEC, 1_000: MESURES_AVANT_ECHEC}

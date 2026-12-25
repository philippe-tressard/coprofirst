"""Le pool de la production n'attend jamais dans le fil de la boucle (#3897).

Le 22/12/2026, la boucle a demandé une connexion alors que les quinze étaient prises :
`QueuePool` l'a fait patienter trente secondes — celles pendant lesquelles elle seule
pouvait faire rendre une connexion —, et le site a basculé. `database.ReserveBornee`
est le pool de `creer_moteur` : dans le fil de la boucle, pendant qu'une requête est
servie, il prend ce qui est libre, ouvre ce que le débordement permet, et REFUSE le
reste sur-le-champ. Un bloc `attente_bornee` donne la même prise, avec un délai court,
au fil qui tient déjà une connexion.

Joué sur un vrai serveur, par un moteur à deux connexions : la classe s'appuie sur les
rouages de `QueuePool._do_get` (`_pool`, `_inc_overflow`, `_dec_overflow`,
`_create_connection`), et c'est ici que tomberait une montée de SQLAlchemy qui les
déplacerait.
"""

from __future__ import annotations

import asyncio
import threading
import time
from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, exc, text

from app import connexions_tenues, contexte, database
from app.database import ConnexionRefusee, ReserveBornee, attente_bornee
from tests.aides_boucle import au_fil_de_la_boucle
from tests.aides_connexions import secondes_attendues

#: Un délai de pool que rien ne doit atteindre : l'attendre ferait durer le test, et
#: lèverait l'erreur de `QueuePool`, pas `ConnexionRefusee`.
JAMAIS_ATTEINT = 20.0


@contextmanager
def _reserve(delai: float = JAMAIS_ATTEINT):
    """Un moteur à DEUX connexions — une, et une de débordement — sur la base du
    processus : la production, à la taille près."""
    moteur = create_engine(
        database.engine.url,
        poolclass=ReserveBornee,
        pool_size=1,
        max_overflow=1,
        pool_timeout=delai,
    )
    try:
        yield moteur
    finally:
        moteur.dispose()


@contextmanager
def _tenues(moteur, nombre: int):
    """`nombre` connexions prises, et rendues à la sortie."""
    connexions = [moteur.connect() for _ in range(nombre)]
    try:
        yield connexions
    finally:
        for connexion in connexions:
            connexion.close()


def _lire(moteur) -> int:
    with moteur.connect() as connexion:
        return connexion.execute(text("select 1")).scalar_one()


# ── Dans le fil de la boucle, pendant qu'une requête est servie ──────────────


def test_une_connexion_libre_se_prend():
    with _reserve() as moteur:
        assert au_fil_de_la_boucle(lambda: _lire(moteur)) == 1  # ouverte
        assert au_fil_de_la_boucle(lambda: _lire(moteur)) == 1  # rendue, puis reprise


def test_le_debordement_s_ouvre():
    with _reserve() as moteur, _tenues(moteur, 1):
        assert au_fil_de_la_boucle(lambda: _lire(moteur)) == 1


def test_tout_est_pris_la_connexion_se_refuse_sur_le_champ():
    """Le cas de l'incident : une erreur tout de suite, jamais l'attente du délai."""
    with _reserve() as moteur, _tenues(moteur, 2):
        debut = time.monotonic()
        with pytest.raises(ConnexionRefusee, match="fil de la boucle"):
            au_fil_de_la_boucle(lambda: _lire(moteur))
        assert time.monotonic() - debut < JAMAIS_ATTEINT / 2


def test_le_refus_rend_la_place_qu_il_n_a_pas_prise():
    with _reserve() as moteur:
        with _tenues(moteur, 2):
            with pytest.raises(ConnexionRefusee):
                au_fil_de_la_boucle(lambda: _lire(moteur))
        with _tenues(moteur, 2):  # ni fuite ni place comptée en trop
            pass


# ── Ailleurs : le délai du pool, comme avant ─────────────────────────────────


def test_un_fil_attend_le_delai_du_pool():
    with _reserve(delai=0.3) as moteur, _tenues(moteur, 2):
        debut = time.monotonic()
        with pytest.raises(exc.TimeoutError) as refus:
            _lire(moteur)
        assert not isinstance(refus.value, ConnexionRefusee)
        assert time.monotonic() - debut >= 0.25


def test_le_demarrage_attend_comme_un_fil():
    """`lifespan` lit la base dans le fil de la boucle, avant de servir : il ne retient
    personne, et garde le délai du pool."""

    async def demarrer():
        return _lire(moteur)

    with _reserve(delai=0.3) as moteur:
        assert asyncio.run(demarrer()) == 1
        with _tenues(moteur, 2):
            with pytest.raises(exc.TimeoutError) as refus:
                asyncio.run(demarrer())
            assert not isinstance(refus.value, ConnexionRefusee)


# ── Un fil qui tient déjà une connexion : l'attente bornée ───────────────────


def test_une_attente_bornee_se_refuse_a_son_terme():
    with _reserve() as moteur, _tenues(moteur, 2):
        debut = time.monotonic()
        with attente_bornee(0.2), pytest.raises(ConnexionRefusee, match="attente bornée"):
            _lire(moteur)
        assert 0.15 <= time.monotonic() - debut < JAMAIS_ATTEINT / 2


def test_une_attente_bornee_prend_la_connexion_rendue_entre_temps():
    with _reserve() as moteur, _tenues(moteur, 2) as connexions:
        rendre = threading.Timer(0.1, connexions[0].close)
        rendre.start()
        try:
            with attente_bornee(JAMAIS_ATTEINT / 2):
                assert _lire(moteur) == 1
        finally:
            rendre.join()


def test_une_place_liberee_sans_rien_rendre_se_reprend():
    """Le pool purgé pendant l'attente (`get_session` le fait sur une panne) : plus rien
    ne reviendra dans la file, mais une place est libre — elle se prend au terme."""
    with _reserve() as moteur, _tenues(moteur, 2):
        ancien = moteur.pool
        purger = threading.Timer(0.1, moteur.dispose)
        purger.start()
        try:
            with attente_bornee(0.4):
                prise = ancien.connect()
            prise.close()
        finally:
            purger.join()


def test_hors_du_bloc_le_delai_du_pool_revient():
    with _reserve(delai=0.3) as moteur, _tenues(moteur, 2):
        with attente_bornee(0.05), pytest.raises(ConnexionRefusee):
            _lire(moteur)
        with pytest.raises(exc.TimeoutError) as refus:
            _lire(moteur)
        assert not isinstance(refus.value, ConnexionRefusee)


# ── La recette de la production ──────────────────────────────────────────────


def test_la_production_prend_ce_pool():
    assert isinstance(database.engine.pool, ReserveBornee)
    assert isinstance(contexte.moteur().pool, ReserveBornee)


def test_la_reserve_survit_a_la_purge():
    """`dispose()` reconstruit le pool par sa classe : la règle ne se perd pas à la
    première panne de base."""
    with _reserve() as moteur:
        moteur.dispose()
        assert isinstance(moteur.pool, ReserveBornee)
        with _tenues(moteur, 2):
            with pytest.raises(ConnexionRefusee):
                au_fil_de_la_boucle(lambda: _lire(moteur))


# ── Une requête qui demande une SECONDE connexion du même pool (#3899) ───────


def test_une_seconde_connexion_de_la_requete_n_attend_que_sa_borne(monkeypatch):
    """🔴 Quinze requêtes qui attendent chacune la seconde ne rendent jamais la première :
    la requête qui en tient une n'attend pas le délai du pool."""
    monkeypatch.setattr(connexions_tenues, "ATTENTE_SECONDE", 0.2)
    with (
        secondes_attendues(),
        _reserve() as moteur,
        connexions_tenues.comptees(),
        _tenues(moteur, 2),
    ):
        debut = time.monotonic()
        with pytest.raises(ConnexionRefusee, match="seconde connexion de la requête"):
            _lire(moteur)
        assert 0.15 <= time.monotonic() - debut < JAMAIS_ATTEINT / 2


def test_la_premiere_connexion_de_la_requete_attend_le_delai_du_pool():
    with _reserve(delai=0.3) as moteur, _tenues(moteur, 2), connexions_tenues.comptees():
        with pytest.raises(exc.TimeoutError) as refus:
            _lire(moteur)
        assert not isinstance(refus.value, ConnexionRefusee)


def test_une_connexion_d_un_autre_pool_ne_compte_pas():
    """Le registre de la plateforme a son pool : y tenir une connexion ne borne rien ici."""
    with _reserve(delai=0.3) as moteur, _reserve() as autre:
        with _tenues(moteur, 2), connexions_tenues.comptees(), _tenues(autre, 1):
            with pytest.raises(exc.TimeoutError) as refus:
                _lire(moteur)
            assert not isinstance(refus.value, ConnexionRefusee)

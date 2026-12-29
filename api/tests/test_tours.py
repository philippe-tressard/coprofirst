"""Chacun son tour : la file des traitements lourds (`utils/tours`).

Les fils se synchronisent par des événements, jamais par une durée : un tour est « pris »
quand la file le dit (`_attendre_que`), et l'ordre se lit dans une liste.
"""

from __future__ import annotations

import asyncio
import contextvars
import re
import threading
import time
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.utils import tours


@pytest.fixture(autouse=True)
def file_vide():
    assert tours._etat.demandes == [], "un test précédent a laissé un tour pris"
    yield
    assert tours._etat.demandes == [], "un tour n'a pas été rendu"


def _attendre_que(condition) -> None:
    fin = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < fin, "l'état attendu n'est jamais venu"
        time.sleep(0.002)


class _Personne:
    """Un traitement dans son fil, au nom de `reseau` — `None` : une tâche interne."""

    def __init__(self, reseau: str | None, file: str = tours.IMAGE, ordre: list | None = None):
        self.fin, self.refus, self.entre = threading.Event(), None, threading.Event()
        self._ordre = ordre

        def travailler():
            try:
                if reseau is None:
                    self._prendre(file)
                else:
                    with tours.visite(reseau, None):
                        self._prendre(file, reseau)
            except HTTPException as exc:
                self.refus = exc

        avant = len(tours._etat.demandes)
        self.fil = threading.Thread(
            target=contextvars.Context().run, args=(travailler,), daemon=True
        )
        self.fil.start()
        _attendre_que(lambda: len(tours._etat.demandes) > avant or not self.fil.is_alive())

    def _prendre(self, file: str, nom: str | None = None) -> None:
        with tours.tour(file):
            if self._ordre is not None:
                self._ordre.append(nom)
            self.entre.set()
            assert self.fin.wait(20)

    def finir(self) -> None:
        self.fin.set()
        self.fil.join(10)
        assert not self.fil.is_alive()


def _en_cours(file: str) -> int:
    return sum(d.en_cours for d in tours._etat.demandes if d.file == file)


@pytest.mark.parametrize("file", sorted(tours.PLACES))
def test_pas_plus_de_traitements_simultanes_que_de_places(file):
    places = tours.PLACES[file]
    gens = [_Personne(f"r{i}", file) for i in range(places + 2)]
    _attendre_que(lambda: _en_cours(file) == places)
    assert [p.entre.is_set() for p in gens] == [True] * places + [False] * 2
    gens[0].finir()
    assert gens[places].entre.wait(10), "la place rendue revient au suivant"
    for p in gens[1:]:
        p.finir()


def test_une_file_pleine_n_arrete_pas_les_autres():
    gens = [_Personne(f"r{i}", tours.PDF) for i in range(tours.PLACES[tours.PDF])]
    photo = _Personne("r9", tours.IMAGE)
    assert photo.entre.wait(10)
    for p in [*gens, photo]:
        p.finir()


def test_le_tour_va_a_qui_occupe_le_moins_de_places(monkeypatch):
    """Quelqu'un qui en demande quatre ne fait pas passer les siennes avant la suivante."""
    monkeypatch.setitem(tours.PLACES, tours.IMAGE, 2)
    ordre: list = []
    pressee = [_Personne("pressee", ordre=ordre) for _ in range(4)]
    suivante = _Personne("suivante", ordre=ordre)
    pressee[0].finir()
    assert suivante.entre.wait(10)
    assert ordre == ["pressee", "pressee", "suivante"]
    for p in [*pressee[1:], suivante]:
        p.finir()


def test_la_part_d_une_personne_ne_prend_pas_celle_des_autres():
    pressee = [_Personne("pressee") for _ in range(tours.PAR_VISITEUR_MAX)]
    de_trop = _Personne("pressee")
    assert de_trop.refus is not None and de_trop.refus.status_code == 429
    assert de_trop.refus.detail == tours.TROP_EN_MEME_TEMPS
    assert de_trop.refus.headers["Retry-After"]
    autre = _Personne("autre")
    assert autre.refus is None
    for p in [*pressee, autre]:
        p.finir()


def test_les_demandes_engagees_laissent_des_connexions_au_reste_du_site():
    """Chaque demande d'un visiteur tient sa connexion : le pool en a quinze."""
    from app.contexte import _moteurs  # noqa: F401 — la réserve vit avec les moteurs
    from app.database import creer_moteur

    reserve = creer_moteur("postgresql+psycopg://x@127.0.0.1/x").pool
    assert tours.PREMIERES_MAX <= (reserve.size() + reserve._max_overflow) * 2 / 3
    files = [tours.PDF, tours.IMAGE, tours.CLASSEUR]
    gens = [_Personne(f"r{i}", files[i % 3]) for i in range(tours.PREMIERES_MAX)]
    assert not any(p.refus for p in gens)
    de_trop = _Personne("r99", tours.PDF)
    assert de_trop.refus is not None and de_trop.refus.status_code == 429
    interne = _Personne(None, tours.PDF)
    assert interne.refus is None, "une tâche interne n'est jamais refusée"
    for p in [*gens, interne]:
        p.finir()


def test_deux_personnes_a_leur_part_pleine_n_en_refusent_pas_une_troisieme():
    assert 2 * tours.PAR_VISITEUR_MAX <= tours.ENGAGEES_MAX < tours.PREMIERES_MAX
    gens = [_Personne(f"r{i % 2}") for i in range(2 * tours.PAR_VISITEUR_MAX)]
    troisieme = _Personne("r9")
    assert troisieme.refus is None
    seconde = _Personne("r9")
    assert seconde.refus is not None, "passé le plafond commun, chacun n'a que sa première"
    for p in [*gens, troisieme]:
        p.finir()


def test_une_attente_trop_longue_se_refuse_et_ne_laisse_rien(monkeypatch):
    monkeypatch.setattr(tours, "ATTENTE_MAX_S", 0.05)
    occupe = _Personne("a", tours.ARCHIVE)
    lasse = _Personne("b", tours.ARCHIVE)
    lasse.fil.join(10)
    assert lasse.refus is not None and lasse.refus.status_code == 429
    interne = _Personne(None, tours.ARCHIVE)
    occupe.finir()
    assert interne.entre.wait(10), "l'interne a attendu au-delà du délai d'un visiteur"
    interne.finir()


def test_une_erreur_dans_le_traitement_rend_la_place():
    with pytest.raises(RuntimeError), tours.tour(tours.ARCHIVE):
        raise RuntimeError("panne")
    with tours.tour(tours.ARCHIVE):
        pass


def test_apres_la_reponse_et_dans_un_bloc_sans_refus_on_n_est_plus_un_visiteur():
    async def requete():
        envoyes = []

        async def send(message):
            envoyes.append(message)

        with tours.visite("192.0.2.1", send) as envoyer:
            assert tours._cle_courante() == "reseau:192.0.2.1"
            tours.nommer_le_compte("copro", 12)
            assert tours._cle_courante() == "compte:copro:12"
            with tours.sans_refus():
                assert tours._cle_courante() is None
            await envoyer({"type": "http.response.start", "status": 200})
            await envoyer({"type": "http.response.body", "more_body": True})
            assert tours._cle_courante() == "compte:copro:12"
            await envoyer({"type": "http.response.body"})
            assert tours._cle_courante() is None, "une tâche de fond n'est jamais refusée"
        assert len(envoyes) == 3
        assert tours._cle_courante() is None

    asyncio.run(requete())


def test_une_requete_authentifiee_porte_son_compte(monkeypatch):
    """Le câblage : l'intergiciel nomme le réseau, l'authentification nomme le compte."""
    from fastapi import Depends
    from fastapi.testclient import TestClient

    from app import contexte
    from app.auth import deps
    from app.database import get_session

    vus: list = []
    app = __import__("fastapi").FastAPI()

    @app.get("/anonyme")
    def anonyme():
        vus.append(tours._cle_courante())

    @app.get("/compte")
    def compte(_=Depends(deps._get_current_user)):
        vus.append(tours._cle_courante())

    class _Compte:
        id, actif, hashed_password, generation_sessions = 12, True, "x", 0

    class _Session:
        def get(self, *_a):
            return _Compte()

    monkeypatch.setattr(
        deps,
        "decode_token",
        lambda _j: {"type": "access", "sub": "12", "pwd": deps.empreinte_du_compte("x", 0)},
    )
    app.dependency_overrides[get_session] = lambda: _Session()
    app.add_middleware(contexte.ResolutionCopropriete)
    client = TestClient(app, base_url="http://localhost")
    client.get("/anonyme")
    client.get("/compte", cookies={"access_token": "x"})
    assert vus == ["reseau:testclient", f"compte:{contexte.courante().identifiant}:12"]


def test_l_api_n_a_qu_un_processus():
    """Deux processus auraient chacun leurs files : les places compteraient double."""
    lancement = (Path(__file__).parents[1] / "start.sh").read_text()
    [ligne] = [li for li in lancement.splitlines() if re.match(r"\s*exec uvicorn ", li)]
    assert "--workers" not in ligne
    assert "WEB_CONCURRENCY" not in lancement

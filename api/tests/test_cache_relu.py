"""Une valeur gardée en mémoire et relue en base : les quatre règles (#3897).

`utils/cache_relu` porte, écrites une fois, les règles que l'arbre des périmètres, les
bâtiments d'un compte et les statuts hérités d'un aidant écrivaient chacun — sans les
deux qui ont manqué le 22/12/2026 : ne jamais relire dans le fil de la boucle, et ne
pas recommencer à chaque appel après un échec.

Les durées se raccourcissent par `monkeypatch` : le module les lit à chaque appel.
"""

from __future__ import annotations

import threading
import time

import pytest
from sqlalchemy import create_engine, text
from sqlmodel import Session

from app import contexte, database
from app.utils import cache_relu
from tests.aides_boucle import au_fil_de_la_boucle

REPLI = "repli"


@pytest.fixture()
def cache(request):
    """Un cache à lui pour chaque test, oublié à la sortie."""
    nom = f"essai.{request.node.name}"
    yield nom
    cache_relu.oublier(nom)


class Lecteur:
    """Ce qu'on relit : compte ses lectures, rend ce qu'on lui dit, ou lève."""

    def __init__(self, *valeurs):
        self.valeurs = list(valeurs)
        self.lectures = 0
        self.illisibles: list[Exception] = []

    def __call__(self, _session):
        self.lectures += 1
        rendu = self.valeurs.pop(0) if len(self.valeurs) > 1 else self.valeurs[0]
        if isinstance(rendu, Exception):
            raise rendu
        return rendu

    def valeur(self, cache: str, cle="cle"):
        return cache_relu.valeur(cache, cle, self, repli=REPLI, illisible=self.illisibles.append)


def _perimee(monkeypatch) -> None:
    """Toute valeur a désormais vécu."""
    monkeypatch.setattr(cache_relu, "DUREE_DE_VIE", 0.0)


# ── Fraîche, puis relue ──────────────────────────────────────────────────────


def test_une_valeur_fraiche_ne_se_relit_pas(cache):
    lecteur = Lecteur("lue")
    assert [lecteur.valeur(cache) for _ in range(3)] == ["lue"] * 3
    assert lecteur.lectures == 1


def test_elle_se_relit_quand_elle_a_vecu(cache, monkeypatch):
    lecteur = Lecteur("avant", "après")
    assert lecteur.valeur(cache) == "avant"
    _perimee(monkeypatch)
    assert lecteur.valeur(cache) == "après"
    assert lecteur.lectures == 2


def test_chaque_cle_a_sa_valeur(cache):
    un, deux = Lecteur("un"), Lecteur("deux")
    assert (un.valeur(cache, 1), deux.valeur(cache, 2)) == ("un", "deux")
    assert (un.valeur(cache, 1), deux.valeur(cache, 2)) == ("un", "deux")
    assert (un.lectures, deux.lectures) == (1, 1)


def test_la_relecture_passe_par_une_session_de_la_copropriete(cache):
    def relire(session):
        return session.exec(text("select 41 + 1")).scalar_one()  # type: ignore[call-overload]

    assert cache_relu.valeur(cache, "cle", relire, repli=0, illisible=pytest.fail) == 42


# ── Un seul fil relit ────────────────────────────────────────────────────────


def test_un_seul_fil_relit_et_les_autres_attendent_sa_valeur(cache):
    """Huit requêtes d'une page, cache oublié : UNE lecture, pas huit connexions."""
    entre, peut_finir = threading.Event(), threading.Event()
    lecteur = Lecteur("lue")

    def relire(session):
        entre.set()
        assert peut_finir.wait(10)
        return lecteur(session)

    rendus: list[str] = []

    def demander():
        rendus.append(cache_relu.valeur(cache, "cle", relire, repli=REPLI, illisible=pytest.fail))

    fils = [threading.Thread(target=demander) for _ in range(8)]
    for fil in fils:
        fil.start()
    assert entre.wait(10)
    peut_finir.set()
    for fil in fils:
        fil.join(10)
    assert rendus == ["lue"] * 8
    assert lecteur.lectures == 1


def test_pendant_la_relecture_les_autres_gardent_la_valeur_d_avant(cache, monkeypatch):
    lecteur = Lecteur("avant")
    assert lecteur.valeur(cache) == "avant"
    _perimee(monkeypatch)
    entre, peut_finir = threading.Event(), threading.Event()

    def relire_lentement(_session):
        entre.set()
        assert peut_finir.wait(10)
        return "après"

    rendu: list[str] = []
    fil = threading.Thread(
        target=lambda: rendu.append(
            cache_relu.valeur(cache, "cle", relire_lentement, repli=REPLI, illisible=pytest.fail)
        )
    )
    fil.start()
    assert entre.wait(10)
    #  Ni attente ni seconde lecture : la valeur d'avant, tout de suite.
    assert lecteur.valeur(cache) == "avant"
    assert lecteur.lectures == 1
    peut_finir.set()
    fil.join(10)
    assert rendu == ["après"]


# ── L'échec ──────────────────────────────────────────────────────────────────


def test_un_echec_rend_le_repli_et_le_dit_une_fois(cache):
    lecteur = Lecteur(RuntimeError("base indisponible"))
    assert [lecteur.valeur(cache) for _ in range(50)] == [REPLI] * 50
    #  Les cinquante éléments d'une liste ne paient pas cinquante attentes.
    assert lecteur.lectures == 1
    assert [str(exc) for exc in lecteur.illisibles] == ["base indisponible"]


def test_apres_l_echec_la_lecture_se_retente(cache, monkeypatch):
    lecteur = Lecteur(RuntimeError("base indisponible"), "revenue")
    assert lecteur.valeur(cache) == REPLI
    monkeypatch.setattr(cache_relu, "REPRISE_APRES_ECHEC", 0.0)
    assert lecteur.valeur(cache) == "revenue"
    assert lecteur.valeur(cache) == "revenue"
    assert lecteur.lectures == 2


def test_un_echec_efface_la_valeur_d_avant(cache, monkeypatch):
    """Un contrôle qui n'a pas pu se rejouer ne dit pas OK : le repli, pas l'ancienne."""
    lecteur = Lecteur("avant", RuntimeError("base indisponible"))
    assert lecteur.valeur(cache) == "avant"
    _perimee(monkeypatch)
    assert lecteur.valeur(cache) == REPLI
    assert lecteur.valeur(cache) == REPLI
    assert au_fil_de_la_boucle(lambda: lecteur.valeur(cache)) == REPLI
    assert lecteur.lectures == 2


def test_la_relecture_n_attend_pas_le_delai_du_pool(cache, monkeypatch):
    """Toutes les connexions prises — une page qui charge : la relecture renonce au terme
    de son attente bornée, pas des trente secondes du pool.

    Sur un pool à DEUX connexions, de la classe de la production : tenir les quinze du
    vrai dépasserait ce qu'un worker de la CI a le droit de tenir (`mesure-postgresql.sh`).
    """
    monkeypatch.setattr(cache_relu, "ATTENTE_DE_LA_CONNEXION", 0.2)
    moteur = create_engine(
        database.engine.url, poolclass=database.ReserveBornee, pool_size=1, max_overflow=1
    )
    monkeypatch.setattr(contexte, "nouvelle_session", lambda: Session(moteur))
    tenues = [moteur.connect() for _ in range(2)]
    illisibles: list[Exception] = []
    try:
        debut = time.monotonic()
        rendu = cache_relu.valeur(
            cache,
            "cle",
            lambda session: session.exec(text("select 1")).scalar_one(),  # type: ignore[call-overload]
            repli=REPLI,
            illisible=illisibles.append,
        )
        duree = time.monotonic() - debut
    finally:
        for connexion in tenues:
            connexion.close()
        moteur.dispose()
    assert rendu == REPLI
    assert [type(exc) for exc in illisibles] == [database.ConnexionRefusee]
    assert 0.15 <= duree < 10.0


def test_pendant_la_relecture_une_valeur_trop_vieille_ne_se_rend_pas(cache, monkeypatch):
    """La valeur d'avant ne se rend, pendant qu'un autre fil relit, que si elle a moins
    d'`AGE_MAXIMAL` : une décision d'accès ne se prend pas sur une lecture sans âge."""
    lecteur = Lecteur("avant")
    assert lecteur.valeur(cache) == "avant"
    _perimee(monkeypatch)
    monkeypatch.setattr(cache_relu, "AGE_MAXIMAL", 0.0)
    en_lecture, finir = threading.Event(), threading.Event()

    def _lente(_session):
        en_lecture.set()
        finir.wait(5)
        return "relue"

    rendus: list[str] = []
    lit = threading.Thread(
        target=lambda: rendus.append(
            cache_relu.valeur(cache, "cle", _lente, repli=REPLI, illisible=lambda _e: None)
        )
    )
    attend = threading.Thread(target=lambda: rendus.append(lecteur.valeur(cache)))
    lit.start()
    assert en_lecture.wait(5)
    attend.start()
    attend.join(0.3)
    assert attend.is_alive(), "le second fil a rendu la valeur d'avant, sans âge"
    monkeypatch.setattr(cache_relu, "DUREE_DE_VIE", 30.0)
    finir.set()
    lit.join(5)
    attend.join(5)
    assert rendus == ["relue", "relue"]


# ── Dans le fil de la boucle : rien ne se lit ────────────────────────────────


def test_au_fil_de_la_boucle_une_valeur_jamais_lue_rend_le_repli(cache):
    lecteur = Lecteur("lue")
    assert au_fil_de_la_boucle(lambda: lecteur.valeur(cache)) == REPLI
    assert lecteur.lectures == 0
    assert [type(exc) for exc in lecteur.illisibles] == [cache_relu.JamaisLue]
    #  Un fil, lui, la lit — et la boucle la trouve ensuite.
    assert lecteur.valeur(cache) == "lue"
    assert au_fil_de_la_boucle(lambda: lecteur.valeur(cache)) == "lue"


def test_au_fil_de_la_boucle_une_valeur_vieillie_se_rend_sans_relire(cache, monkeypatch):
    lecteur = Lecteur("avant", "après")
    assert lecteur.valeur(cache) == "avant"
    _perimee(monkeypatch)
    assert au_fil_de_la_boucle(lambda: lecteur.valeur(cache)) == "avant"
    assert lecteur.lectures == 1
    assert lecteur.illisibles == []


def test_au_fil_de_la_boucle_une_valeur_trop_vieille_ne_se_rend_plus(cache, monkeypatch):
    lecteur = Lecteur("avant")
    assert lecteur.valeur(cache) == "avant"
    _perimee(monkeypatch)
    monkeypatch.setattr(cache_relu, "AGE_MAXIMAL", 0.0)
    assert au_fil_de_la_boucle(lambda: lecteur.valeur(cache)) == REPLI
    assert lecteur.lectures == 1


# ── Oublier ──────────────────────────────────────────────────────────────────


def test_oublier_une_cle_la_fait_relire(cache):
    un, deux = Lecteur("un", "un bis"), Lecteur("deux")
    un.valeur(cache, 1), deux.valeur(cache, 2)
    cache_relu.oublier(cache, 1)
    assert (un.valeur(cache, 1), deux.valeur(cache, 2)) == ("un bis", "deux")
    assert (un.lectures, deux.lectures) == (2, 1)


def test_tout_oublier(cache):
    un, deux = Lecteur("un", "un bis"), Lecteur("deux", "deux bis")
    un.valeur(cache, 1), deux.valeur(cache, 2)
    cache_relu.oublier(cache)
    assert (un.valeur(cache, 1), deux.valeur(cache, 2)) == ("un bis", "deux bis")


def test_une_lecture_partie_avant_l_ecriture_ne_revient_pas_apres(cache):
    """Le fil a lu AVANT l'écriture, et range après : sa valeur ne doit servir à personne."""
    entre, peut_finir = threading.Event(), threading.Event()

    def relire_l_ancien(_session):
        entre.set()
        assert peut_finir.wait(10)
        return "d'avant l'écriture"

    fil = threading.Thread(
        target=lambda: cache_relu.valeur(
            cache, "cle", relire_l_ancien, repli=REPLI, illisible=pytest.fail
        )
    )
    fil.start()
    assert entre.wait(10)
    cache_relu.oublier(cache, "cle")  # l'écriture
    peut_finir.set()
    fil.join(10)
    apres = Lecteur("d'après l'écriture")
    assert apres.valeur(cache) == "d'après l'écriture"
    assert apres.lectures == 1

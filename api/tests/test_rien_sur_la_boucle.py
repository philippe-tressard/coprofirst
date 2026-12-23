"""Une requête ne touche pas la base dans le fil de la boucle (#3897).

Le 22/12/2026 à 09:27, le site s'est figé puis a basculé. Le libellé de lieu d'un
contenu était un champ calculé : il s'évaluait à la SÉRIALISATION, que FastAPI joue
dans le fil de la boucle même pour une route `def`, et il lisait l'arbre des périmètres
— la base, quand le cache avait vécu. Les quinze connexions tenues par les requêtes
d'une page, la boucle a attendu trente secondes ce qu'elle seule pouvait faire rendre.

Ce fichier tient :

- **le garde-fou de toute la suite** (`aides_boucle.rien_sur_la_boucle`) VOIT ce défaut,
  remis exprès — un contrôle qui ne sait pas refuser ne garde rien ;
- **le scénario de l'incident** : vingt requêtes d'un coup, l'arbre oublié, sur le vrai
  pool — la boucle ne s'arrête pas, les libellés sont justes ;
- **les libellés de lieu** se calculent quand le schéma est LU (`LieuxServis`), et un
  lieu déclaré est bien servi ;
- **l'arbre** se relit à l'entrée de la requête, et toute requête est marquée servie.
"""

from __future__ import annotations

import asyncio
import threading
import contextvars
import logging
import time
from types import SimpleNamespace

import httpx
import pytest
from pydantic import computed_field
from sqlalchemy import delete, event
from sqlalchemy.engine import Engine
from sqlmodel import Session

from app import boucle, contexte, database
from app.auth.jwt import creer_jeton_acces
from app.main import app
from app.models.core import RoleUtilisateur
from app.models.equipements import Equipement, EquipementPerimetre
from app.models.perimetre import Perimetre
from app.utils import perimetres
from app.utils.limiter import limiter
from app.utils.perimetres.servi import LieuxServis, codes_de
from tests import aides_boucle
from tests.aides_base import compte
from tests.aides_http import base_http, client_http

# ── Le garde-fou voit le défaut ──────────────────────────────────────────────


def _lieu_calcule_a_la_serialisation(self, champ_servi: str) -> str:
    """Le défaut du 22/12/2026 : le champ calculé nomme le lieu quand on le sérialise."""
    champ_des_codes, nommer = self.LIEUX[champ_servi]
    return nommer(codes_de(getattr(self, champ_des_codes, None)), self._langue)


@pytest.fixture()
def moteur():
    with base_http() as m:
        with Session(m) as s:
            s.add(Perimetre(code="ascenseur-a", libelle="Ascenseur A"))
            s.commit()
        yield m


def _poser_un_equipement(http) -> None:
    r = http.post("/equipements", json={"libelle": "Ascenseur", "perimetres": ["ascenseur-a"]})
    assert r.status_code in (200, 201), r.text


def test_le_garde_fou_voit_un_champ_calcule_qui_lit_l_arbre(moteur, monkeypatch):
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    _poser_un_equipement(http)
    monkeypatch.setattr(LieuxServis, "_lieu", _lieu_calcule_a_la_serialisation)
    with aides_boucle.fautes_attendues() as fautes:
        assert http.get("/equipements").status_code == 200
    assert fautes, "le défaut du 22/12/2026 est remis, et le garde-fou ne voit rien"
    assert all("valeur relue en base consultée" in faute for faute in fautes), fautes
    assert any("perimetres/arbre.py" in faute for faute in fautes), fautes


def test_sans_le_defaut_la_meme_route_ne_faute_pas(moteur):
    """Le témoin inverse : la route corrigée, la même donnée, aucune faute."""
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    _poser_un_equipement(http)
    with aides_boucle.fautes_attendues() as fautes:
        assert http.get("/equipements").status_code == 200
    assert fautes == []


def test_le_garde_fou_voit_une_connexion_et_une_instruction_sur_la_boucle():
    """Les deux autres relevés : un pool quelconque, une instruction quelconque."""
    from sqlalchemy import text

    def lire():
        with database.engine.connect() as connexion:
            connexion.execute(text("select 1"))

    async def servir():
        with boucle.requete_servie():
            lire()

    with aides_boucle.fautes_attendues() as fautes:
        asyncio.run(servir())
    assert any(faute.startswith("connexion prise") for faute in fautes), fautes
    assert any(faute.startswith("instruction SQL « select 1 »") for faute in fautes), fautes


def test_le_garde_fou_ne_releve_pas_le_demarrage():
    """Hors requête, le fil de la boucle lit la base sans retenir personne (`lifespan`)."""
    from sqlalchemy import text

    async def demarrer():
        with database.engine.connect() as connexion:
            connexion.execute(text("select 1"))

    with aides_boucle.fautes_attendues() as fautes:
        asyncio.run(demarrer())
    assert fautes == []


# ── Le scénario de l'incident ────────────────────────────────────────────────

REQUETES = 20
DELAI_DU_POOL = 2.0


@pytest.fixture()
def equipements_de_la_base_servie(batiments):
    """Un administrateur et trois équipements situés, dans la base que sert le VRAI pool
    — celle que lit aussi l'arbre des périmètres. Rend le jeton et le lieu attendu."""
    limiter.reset()
    code = next(c for c, noeud in perimetres.arbre().items() if noeud.parent)
    with Session(database.engine) as s:
        admin = compte(s, prefixe="admin", roles_json="admin", email_verifie=True).id
    try:
        yield creer_jeton_acces(admin, "x"), code
    finally:
        with Session(database.engine) as s:
            s.exec(delete(EquipementPerimetre))  # type: ignore[call-overload]
            s.exec(delete(Equipement))  # type: ignore[call-overload]
            s.commit()


def test_vingt_requetes_d_un_coup_l_arbre_oublie(
    equipements_de_la_base_servie, caplog, monkeypatch
):
    jeton, code = equipements_de_la_base_servie
    #  Le VRAI pool, exprès : c'est lui que l'incident a épuisé. Il tient ici jusqu'à
    #  quinze connexions, une seconde au plus — prises sur les trente que la CI réserve
    #  hors de ses workers (`mesure-postgresql.sh`), ce test étant le seul à le faire.
    #  Un défaut revenu attendrait le délai du pool à chaque libellé : deux secondes
    #  suffisent à le voir, sans faire durer le test une demi-heure.
    monkeypatch.setattr(database.engine.pool, "_timeout", DELAI_DU_POOL)
    caplog.set_level(logging.ERROR)
    arrets: list[float] = []

    async def battre():
        precedent = time.monotonic()
        while True:
            await asyncio.sleep(0.01)
            arrets.append(time.monotonic() - precedent)
            precedent = time.monotonic()

    async def jouer():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://testserver") as http:
            http.cookies.set("access_token", jeton)
            for i in range(3):
                r = await http.post(
                    "/equipements", json={"libelle": f"Équipement {i}", "perimetres": [code]}
                )
                assert r.status_code in (200, 201), r.text
            perimetres.invalider_cache()  # le cache a vécu : 28 minutes sans visite
            battement = asyncio.create_task(battre())
            try:
                return await asyncio.gather(*(http.get("/equipements") for _ in range(REQUETES)))
            finally:
                battement.cancel()

    reponses = asyncio.run(jouer())
    assert [r.status_code for r in reponses] == [200] * REQUETES
    attendu = perimetres.perimetre_label([code])
    assert attendu
    for reponse in reponses:
        libelles = [e["perimetres_libelle"] for e in reponse.json() if e["perimetres"]]
        assert libelles == [attendu] * 3
    assert not [m for m in caplog.messages if "illisible" in m]
    assert max(arrets, default=0.0) < DELAI_DU_POOL / 2, "la boucle s'est arrêtée"


# ── Les libellés de lieu se calculent à la lecture ───────────────────────────

_nommes: list[tuple[tuple[str, ...], str]] = []


def _nommer(codes: list[str], langue: str) -> str:
    _nommes.append((tuple(codes), langue))
    return f"{' + '.join(codes)} ({langue})"


class _Contenu(LieuxServis):
    LIEUX = {"lieu_libelle": ("codes", _nommer)}

    codes: list[str] = []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def lieu_libelle(self) -> str:
        return self._lieu("lieu_libelle")


@pytest.fixture()
def nommes():
    _nommes.clear()
    yield _nommes
    _nommes.clear()


def test_le_lieu_se_nomme_a_la_lecture_jamais_a_la_serialisation(nommes):
    lu = _Contenu.model_validate({"codes": ["toit"]})
    assert nommes == [(("toit",), "fr")]
    assert [lu.model_dump()["lieu_libelle"], lu.model_dump_json()] == [
        "toit (fr)",
        '{"codes":["toit"],"lieu_libelle":"toit (fr)"}',
    ]
    assert len(nommes) == 1


def test_un_objet_de_la_base_se_nomme_aussi_a_la_lecture(nommes):
    lu = _Contenu.model_validate(SimpleNamespace(codes=["toit"]), from_attributes=True)
    assert nommes == [(("toit",), "fr")]
    assert lu.model_dump()["lieu_libelle"] == "toit (fr)"


def test_la_langue_posee_le_renomme_une_fois(nommes):
    lu = _Contenu.model_validate({"codes": ["toit"]}).dans_la_langue("en")
    assert nommes == [(("toit",), "fr"), (("toit",), "en")]
    assert lu.dans_la_langue("en").model_dump()["lieu_libelle"] == "toit (en)"
    assert len(nommes) == 2


def test_un_dictionnaire_deja_rendu_garde_son_libelle(nommes):
    """La projection d'un appareil rend des dictionnaires, que FastAPI relit sans la
    langue : le libellé déjà rendu ne retombe pas sur le français."""
    rendu = _Contenu.model_validate({"codes": ["toit"]}).dans_la_langue("en").model_dump()
    nommes.clear()
    relu = _Contenu.model_validate(rendu)
    assert relu.model_dump()["lieu_libelle"] == "toit (en)"
    assert nommes == []


def test_relire_le_schema_deja_lu_ne_renomme_rien(nommes):
    """FastAPI valide la réponse d'une route : l'objet déjà lu passe tel quel."""
    lu = _Contenu.model_validate({"codes": ["toit"]}).dans_la_langue("en")
    nommes.clear()
    assert _Contenu.model_validate(lu).model_dump()["lieu_libelle"] == "toit (en)"
    assert nommes == []


def _schemas_a_lieux(classe=LieuxServis):
    for fille in classe.__subclasses__():
        if fille is not _Contenu:
            yield fille
        yield from _schemas_a_lieux(fille)


def test_chaque_lieu_declare_est_un_champ_servi():
    """`LIEUX` nomme un champ calculé du schéma : sinon le lieu se calcule pour rien, ou
    le champ se calcule ailleurs — à la sérialisation."""
    schemas = set(_schemas_a_lieux())
    assert len(schemas) >= 9, sorted(s.__name__ for s in schemas)
    for schema in schemas:
        orphelins = set(schema.LIEUX) - set(schema.model_computed_fields)
        assert not orphelins, f"{schema.__name__} : {sorted(orphelins)} n'est pas servi"
        assert schema.LIEUX, f"{schema.__name__} hérite de LieuxServis sans déclarer de lieu"


# ── À l'entrée de la requête ─────────────────────────────────────────────────


def test_l_arbre_se_relit_a_l_entree_de_la_requete(batiments):
    """Avant que la requête ne tienne une connexion : plus tard, le fil qui le relirait
    en attendrait une seconde."""
    from fastapi.testclient import TestClient

    perimetres.invalider_cache()
    assert TestClient(app).get("/auth/me").status_code == 401
    instructions: list[str] = []

    def _noter(_conn, _curseur, instruction, *_args):
        instructions.append(instruction)

    event.listen(Engine, "before_cursor_execute", _noter)
    try:
        assert perimetres.arbre()
    finally:
        event.remove(Engine, "before_cursor_execute", _noter)
    assert instructions == [], "l'arbre n'était pas relu : il l'est par ce test"


@pytest.mark.parametrize("chemin", ["/health", "/plateforme/installations"])
def test_une_requete_qui_ne_designe_aucune_copropriete_est_marquee_servie(chemin):
    """Le marqueur se pose avant tout aiguillage : la sonde de santé et le registre des
    installations passent sans copropriété, pas sans la règle. (Une route ordinaire : le
    garde-fou la voit fauter, plus haut — c'est qu'elle est marquée.)"""
    vues: list[bool] = []

    async def temoin(scope, receive, send):
        vues.append(boucle.retient_le_service())

    scope = {"type": "http", "path": chemin, "headers": [], "method": "GET"}
    with aides_boucle.fautes_attendues():
        asyncio.run(contexte.ResolutionCopropriete(temoin)(scope, None, None))
    assert vues == [True]


def test_le_demarrage_n_est_pas_une_requete():
    vues: list[bool] = []

    async def temoin(scope, receive, send):
        vues.append(boucle.retient_le_service())

    asyncio.run(contexte.ResolutionCopropriete(temoin)({"type": "lifespan"}, None, None))
    assert vues == [False]
    assert boucle.retient_le_service() is False  # un fil sans boucle


def test_la_boucle_privee_d_un_fil_ne_retient_personne():
    """Un fil de la requête qui joue `asyncio.run(...)` — l'expédition d'un compte rendu,
    une transcription — hérite du marqueur de la requête et fait tourner SA boucle : elle
    ne retient pas le serveur, et la base s'y attend comme dans tout fil."""
    vues: list[bool] = []

    async def dans_sa_boucle():
        vues.append(boucle.retient_le_service())

    async def servir():
        with boucle.requete_servie():
            fil = threading.Thread(
                target=contextvars.copy_context().run, args=(asyncio.run, dans_sa_boucle())
            )
            fil.start()
            await asyncio.get_running_loop().run_in_executor(None, fil.join)
            vues.append(boucle.retient_le_service())

    with aides_boucle.fautes_attendues():
        asyncio.run(servir())
    assert vues == [False, True]

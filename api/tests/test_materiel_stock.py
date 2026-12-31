"""Un consommable est un stock (#4415, #4420) : on en prend, on en remet, et rien n'attend son
retour. Le prêt d'une clé ou d'un matériel : `test_materiel.py`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlmodel import Session, select

from app.models.core import Utilisateur
from app.models.materiel import QUANTITE_MAX, STOCK_MAX, DetentionObjet, ObjetCommun
from app.utils.materiel import gestes
from tests.aides_concurrence import au_moment_de_valider
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_materiel import (
    EXTERIEUR,
    conseil_fixture,  # noqa: F401 — la fixture `conseil`
    creer_objet,
    faire_geste,
)


def _ampoules(http, **champs) -> dict:
    return creer_objet(http, nature="consommable", libelle="Ampoule E27", quantite=2, **champs)


def test_on_prend_dans_le_stock_jusqu_a_l_epuiser(moteur, conseil):
    ampoules = _ampoules(conseil)
    assert (ampoules["repere"], ampoules["disponibles"]) == ("S-01", 2)
    assert ampoules["etat"] == "disponible"

    reste = faire_geste(conseil, f"{ampoules['id']}/consommer")
    assert (reste["quantite"], reste["disponibles"], reste["etat"]) == (1, 1, "disponible")
    #  La date, jamais le nom : personne ne le rendra (#4420).
    assert reste["vu_le"] is not None and reste["vu_par_nom"] is None
    vide = faire_geste(conseil, f"{ampoules['id']}/consommer")
    assert (vide["quantite"], vide["etat"], vide["a_verifier"]) == (0, "epuise", False)
    faire_geste(conseil, f"{ampoules['id']}/consommer", attendu=409)

    #  Rien n'attend de retour : aucune détention, donc aucun rappel ni aucun nom gardé.
    assert vide["sorties"] == [] and vide["derniere"] is None
    with Session(moteur) as s:
        assert s.exec(select(DetentionObjet)).all() == []


def test_deux_prises_simultanees_en_retirent_deux(moteur, conseil, monkeypatch):
    chemin = _ampoules(conseil)["id"]
    with Session(moteur) as s, ThreadPoolExecutor(max_workers=1) as fil:
        acteur = s.get(Utilisateur, conseil.ident)
        au_moment_de_valider(
            monkeypatch, s, fil, lambda: faire_geste(conseil, f"{chemin}/consommer")
        )
        gestes.consommer(s, chemin, acteur)
    (relu,) = conseil.get("/materiel").json()
    assert (relu["quantite"], relu["etat"]) == (0, "epuise")


def test_un_stock_ne_tombe_pas_en_panne(moteur, conseil):
    url = f"/materiel/{_ampoules(conseil)['id']}"
    assert conseil.patch(url, json={"en_panne": True}).status_code == 422
    #  Une panne posée avant ce refus se lève encore.
    with Session(moteur) as s:
        s.exec(select(ObjetCommun)).one().en_panne = True
        s.commit()
    assert conseil.patch(url, json={"en_panne": False}).json()["etat"] == "disponible"


def test_reapprovisionner_ajoute_au_stock(conseil):
    ampoules = _ampoules(conseil)
    chemin = f"{ampoules['id']}/reapprovisionner"
    assert faire_geste(conseil, chemin, nombre=10)["disponibles"] == 12
    faire_geste(conseil, chemin, attendu=422, nombre=0)
    faire_geste(conseil, chemin, attendu=422, nombre=STOCK_MAX)
    (relu,) = conseil.get("/materiel").json()
    assert relu["quantite"] == 12


@pytest.mark.parametrize("geste", ["prendre", "confier", "perdre"])
def test_un_consommable_ne_se_prete_ni_ne_se_perd(conseil, geste):
    ampoules = _ampoules(conseil)
    corps = {"personne_exterieure": EXTERIEUR} if geste == "confier" else {}
    faire_geste(conseil, f"{ampoules['id']}/{geste}", attendu=422, **corps)
    (relu,) = conseil.get("/materiel").json()
    assert (relu["quantite"], relu["perdus"], relu["sorties"]) == (2, 0, [])


@pytest.mark.parametrize("nature", ["cle", "materiel"])
def test_ce_qui_se_rend_n_est_pas_un_stock(conseil, nature):
    objet = creer_objet(conseil, nature=nature, quantite=3)
    faire_geste(conseil, f"{objet['id']}/consommer", attendu=422)
    faire_geste(conseil, f"{objet['id']}/reapprovisionner", attendu=422, nombre=1)
    (relu,) = conseil.get("/materiel").json()
    assert relu["quantite"] == 3


@pytest.mark.parametrize(
    ("nature", "quantite", "attendu"),
    [
        ("consommable", 0, 201),
        ("consommable", STOCK_MAX, 201),
        ("cle", 0, 422),
        ("cle", QUANTITE_MAX, 201),
        ("materiel", QUANTITE_MAX + 1, 422),
    ],
)
def test_la_quantite_suit_la_nature(conseil, nature, quantite, attendu):
    corps = {"nature": nature, "libelle": "Pile AA", "rangement": "Loge", "quantite": quantite}
    assert conseil.post("/materiel", json=corps).status_code == attendu


def test_un_stock_aux_archives_ne_bouge_plus(conseil):
    ampoules = _ampoules(conseil)
    archivage = conseil.patch(f"/materiel/{ampoules['id']}/archivage", json={"archivee": True})
    assert archivage.status_code == 204
    faire_geste(conseil, f"{ampoules['id']}/consommer", attendu=409)
    faire_geste(conseil, f"{ampoules['id']}/reapprovisionner", attendu=409, nombre=1)

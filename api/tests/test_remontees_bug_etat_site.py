"""L'état que le site annonce au dépôt privé : ce que le robot de livraison en croit, et quand
la référence l'écrit (#3735, spec `remontee-bugs.md` §5)."""

from __future__ import annotations

import json
import logging
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import contrat as contrat_api
from app.main import app as application
from app.utils import etat_base, horloge, installation
from app.utils.remontees_bug import annonce_etat, contrat, correctif, etat_site, github, tri
from tests.aides_remontees_bug import cle_rsa, importer_script  # noqa: F401 — fixture

T0 = horloge.maintenant().replace(microsecond=0)


def _etat(**champs) -> etat_site.EtatDuSite:
    valeurs = dict(emis_le=T0, version_logicielle="4.36.0", version_contrat="4.2.0")
    return etat_site.EtatDuSite(**{**valeurs, "base_repond": True, **champs})


def _ticket(etat=None, *, corps=None, auteur=contrat.APP_DES_NOEUDS, etiquettes=None) -> dict:
    return {
        "number": 12,
        "user": {"login": auteur},
        "labels": [{"name": n} for n in etiquettes or [etat_site.ETIQUETTE]],
        "body": corps if corps is not None else etat_site.ecrire(etat or _etat()),
    }


# ── Ce que le robot croit ───────────────────────────────────────────────────


def test_une_annonce_se_relit_telle_quelle():
    assert etat_site.lire(_ticket()) == _etat()
    windows = etat_site.ecrire(_etat()).replace("\n", "\r\n") + "\r\n"
    assert etat_site.lire(_ticket(corps=windows)) == _etat()


@pytest.mark.parametrize(
    "ticket",
    [
        _ticket(auteur="quelqu-un"),
        _ticket(auteur=contrat.ROBOT_DE_TRI),
        _ticket(etiquettes=[tri.ETIQUETTE_PERMANENTE]),
        _ticket(etiquettes=[etat_site.ETIQUETTE, tri.ETIQUETTE_PERMANENTE]),
        _ticket(corps="**Description**\n\n" + etat_site.ecrire(_etat())),
        _ticket(corps=etat_site.ecrire(_etat()) + "\nautre chose"),
        _ticket(corps=etat_site.ecrire(_etat()).replace('"4.36.0"', '"4.36.0 ; rm"')),
        _ticket(corps=""),
    ],
)
def test_rien_d_autre_n_est_une_annonce(ticket):
    """La même App poste le texte des signalements : un utilisateur qui recopierait une
    annonce mot pour mot ne parle pas au nom du site."""
    assert etat_site.lire(ticket) is None


@pytest.mark.parametrize(
    ("etat", "prouve"),
    [
        (_etat(), True),
        (_etat(emis_le=T0 - etat_site.FRAICHEUR), True),
        (_etat(emis_le=T0 - etat_site.FRAICHEUR - timedelta(seconds=1)), False),
        (_etat(emis_le=T0 + timedelta(minutes=10)), False),
        (_etat(base_repond=False), False),
        (None, False),
    ],
)
def test_une_annonce_perimee_ne_prouve_rien(etat, prouve):
    """Une API morte laisse sa dernière annonce en place : seul son âge le dit."""
    assert (etat_site.defaut(etat, T0) == "") is prouve


def test_la_cadence_laisse_manquer_deux_annonces():
    assert timedelta(minutes=3 * annonce_etat.CADENCE_MINUTES) <= etat_site.FRAICHEUR


def test_la_derniere_annonce_l_emporte():
    ancienne = _ticket(_etat(emis_le=T0 - timedelta(hours=1)))
    assert etat_site.dernier([ancienne, _ticket(), _ticket(auteur="x")]) == _etat()
    assert etat_site.dernier([]) is None


# ── Le script : la seule lecture ────────────────────────────────────────────


@pytest.fixture
def script(monkeypatch):
    monkeypatch.setenv("DEPOT", "x/y")
    monkeypatch.setenv("GH_TOKEN", "jeton")
    return importer_script(monkeypatch, "livrer_signalement")


def _repond(script, monkeypatch, tickets):
    monkeypatch.setattr(script.DepotLu, "_get", lambda self, chemin, **p: tickets)


def test_l_etat_rendu_au_conducteur_porte_les_cles_de_la_configuration(script, monkeypatch, capsys):
    """`valeur_publiee` lit les mêmes noms dans `GET /config` et dans l'annonce."""
    frais = _etat(emis_le=horloge.maintenant())
    _repond(script, monkeypatch, [_ticket(frais)])
    assert script.etat() == 0
    rendu = json.loads(capsys.readouterr().out)
    assert rendu["version_logicielle"] == "4.36.0"
    assert rendu[contrat_api.CLE_PUBLIQUE] == "4.2.0"
    assert script.version_servie(script.DepotLu("x/y", "jeton")) == "4.36.0"


def test_une_annonce_perimee_ne_rend_rien(script, monkeypatch, capsys):
    _repond(script, monkeypatch, [_ticket(_etat(emis_le=T0 - timedelta(hours=2)))])
    assert script.etat() == 1
    sortie = capsys.readouterr()
    assert sortie.out == "" and "vieille de" in sortie.err
    assert script.version_servie(script.DepotLu("x/y", "jeton")) == ""


# ── La tâche de la référence ────────────────────────────────────────────────


@pytest.fixture
def github_simule(monkeypatch, cle_rsa):
    """Un dépôt privé : ses tickets par étiquette, et ce qu'on lui écrit."""
    depot = {"tickets": {}, "etiquette": 200, "ecrits": []}

    def repondre(requete: httpx.Request) -> httpx.Response:
        chemin = requete.url.path
        if chemin.endswith("/access_tokens"):
            return httpx.Response(201, json={"token": "t"}, request=requete)
        if "/labels/" in chemin:
            return httpx.Response(depot["etiquette"], json={}, request=requete)
        if requete.method == "GET":
            lus = depot["tickets"].get(requete.url.params["labels"], [])
            return httpx.Response(200, json=lus, request=requete)
        depot["ecrits"].append((requete.method, chemin, json.loads(requete.content)))
        code = 201 if requete.method == "POST" else 200
        return httpx.Response(code, json={}, request=requete)

    client = httpx.Client
    monkeypatch.setattr(
        github.httpx, "Client", lambda **k: client(transport=httpx.MockTransport(repondre))
    )
    monkeypatch.setattr(installation, "est_reference", lambda: True)
    monkeypatch.setattr(annonce_etat, "_dernier_refus", {})
    monkeypatch.setattr(installation, "version_logicielle", lambda: "4.36.0")
    return depot


def _annonce(version="4.36.0"):
    etat = _etat(version_logicielle=version, version_contrat=contrat_api.VERSION_CONTRAT)
    return _ticket(etat)


def test_la_premiere_annonce_ouvre_le_ticket_avec_sa_seule_etiquette(github_simule):
    assert annonce_etat.annoncer()
    ((methode, _, envoye),) = github_simule["ecrits"]
    assert methode == "POST" and envoye["labels"] == [etat_site.ETIQUETTE]
    lu = etat_site.lire(_ticket(corps=envoye["body"]))
    assert lu.version_logicielle == "4.36.0" and lu.base_repond


def test_sans_etiquette_rien_ne_s_ouvre(github_simule):
    """Le ticket se retrouve par elle : sans elle, il s'en ouvrirait un à chaque passage."""
    github_simule["etiquette"] = 404
    assert not annonce_etat.annoncer() and github_simule["ecrits"] == []


def test_ensuite_le_meme_ticket_se_reecrit_seulement_si_quelqu_un_l_attend(github_simule):
    github_simule["tickets"][etat_site.ETIQUETTE] = [_annonce()]
    assert not annonce_etat.annoncer() and github_simule["ecrits"] == []
    github_simule["tickets"][correctif.PROPOSE] = [{"number": 7}]
    assert annonce_etat.annoncer()
    ((methode, chemin, envoye),) = github_simule["ecrits"]
    assert methode == "PATCH" and chemin.endswith("/issues/12") and set(envoye) == {"body"}


def test_une_version_neuve_s_annonce_sans_qu_on_l_attende(github_simule):
    github_simule["tickets"][etat_site.ETIQUETTE] = [_annonce("4.35.0")]
    assert annonce_etat.annoncer()


def test_une_base_muette_se_dit(github_simule, monkeypatch):
    monkeypatch.setattr(etat_base, "etat", lambda: etat_base.INDISPONIBLE)
    assert annonce_etat.annoncer()
    assert '"base_repond": false' in github_simule["ecrits"][0][2]["body"]


def _panne(quoi):
    def lever(*args, **kwargs):
        raise quoi

    return lever


@pytest.mark.parametrize(
    "panne",
    [
        "étiquette absente",
        httpx.ConnectError("réseau coupé"),
        httpx.ReadTimeout("GitHub muet"),
        github.RemonteeImpossible("jeton refusé (HTTP 401)"),
        ValueError("inattendu"),
    ],
    ids=["etiquette", "reseau", "delai", "jeton", "inattendu"],
)
def test_un_site_qui_ne_peut_pas_annoncer_sert_comme_avant(
    github_simule, monkeypatch, caplog, panne
):
    """Rien ne lève, rien ne s'alerte : une ligne au journal par cause, jamais une par passage,
    et jamais au niveau ERROR, que le pré-check compte. Le site répond pendant ce temps."""
    if isinstance(panne, str):
        github_simule["etiquette"] = 404
    else:
        monkeypatch.setattr(github, "_appeler", _panne(panne))
    with caplog.at_level("INFO"):
        assert [annonce_etat.annoncer() for _ in range(5)] == [False] * 5
        assert TestClient(application).get("/health").status_code == 200
    lignes = [r for r in caplog.records if "non annoncé" in r.getMessage()]
    assert [r.levelname for r in lignes] == ["WARNING"]
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_une_panne_qui_revient_se_redit(github_simule, caplog):
    for etiquette in (404, 200, 404):
        github_simule["etiquette"] = etiquette
        annonce_etat.annoncer()
    assert sum("non annoncé" in r.getMessage() for r in caplog.records) == 2


def test_hors_de_la_reference_rien_ne_part(github_simule, monkeypatch):
    monkeypatch.setattr(installation, "est_reference", lambda: False)
    assert not annonce_etat.annoncer() and github_simule["ecrits"] == []

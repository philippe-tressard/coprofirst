"""Les requêtes lentes, et la boucle figée dite SANS elle (#3900).

Le 22/12/2026 (#3897), la boucle de l'API s'est figée et rien ne disait ce qu'elle
servait. Ce fichier tient :
- le fait : boucle réellement bloquée, le fil de garde écrit le vidage PENDANT le
  blocage — requêtes en cours et pile du fil de la boucle. Un vidage qui passerait par
  la boucle n'arriverait qu'après, ou jamais (le conteneur tué, sortie 137) ;
- la ligne d'une requête lente, servie par l'application : le gabarit de la route,
  jamais le chemin, la requête, l'hôte ni une adresse (#1300) ;
- la cadence : une ligne par épisode, puis une par `CADENCE_VIDAGE`.
"""

from __future__ import annotations

import asyncio
import logging
import threading

import pytest
from fastapi.testclient import TestClient

from app import requetes_en_cours as R


def test_a_vider_une_par_episode_puis_a_la_cadence(monkeypatch):
    monkeypatch.setattr(R, "SEUIL_FIGEE", 5.0)
    monkeypatch.setattr(R, "CADENCE_VIDAGE", 60.0)
    assert not R.a_vider(4.9, None, 1000.0)
    assert R.a_vider(5.0, None, 1000.0)
    assert not R.a_vider(30.0, 1000.0, 1030.0)
    assert R.a_vider(65.0, 1000.0, 1060.0)


def test_le_gabarit_jamais_le_chemin():
    class Route:
        path = "/tickets/{ticket_id}"

    assert R.gabarit({"path": "/tickets/123", "route": Route()}) == "/tickets/{ticket_id}"
    assert R.gabarit({"path": "/auth/reinitialiser/jeton-secret"}) == "non routée"
    assert R.ligne_lente("GET", "/tickets/{ticket_id}", None, 3.04) == (
        "Requête lente : GET /tickets/{ticket_id} → abandonnée en 3,0 s"
    )


def test_une_requete_lente_dit_son_gabarit_et_rien_de_personnel(monkeypatch, caplog):
    from app.main import app

    monkeypatch.setattr(R, "SEUIL_LENTE", 0.0)
    caplog.set_level(logging.WARNING, logger="hostachy.requetes")
    with TestClient(app) as client:
        reponse = client.get(
            "/tickets/48213?courriel=resident@exemple.test",
            headers={"X-Forwarded-For": "203.0.113.7"},
        )
    lignes = [r.getMessage() for r in caplog.records if r.name == "hostachy.requetes"]
    servie = [ligne for ligne in lignes if "/tickets/{" in ligne]
    assert servie, f"aucune ligne lente pour la route servie : {lignes}"
    assert f"→ {reponse.status_code} en " in servie[0]
    journal = "\n".join(lignes)
    for fuite in ("48213", "exemple.test", "203.0.113.7", "testserver", "courriel"):
        assert fuite not in journal, f"« {fuite} » paraît dans le journal des requêtes"
    assert not R._en_cours, "une requête servie est restée inscrite"


@pytest.mark.parametrize(
    ("demande", "gabarit"),
    [
        #  Un routeur inclus dans un paquet : « /installation » seul, le 23/12/2026.
        ("/admin/installation", "/admin/installation"),
        ("/admin/fiches/personnes/48213/pdf", "/admin/fiches/personnes/{compte_id}/pdf"),
        #  Un routeur monté directement, puis une route sans préfixe.
        ("/tickets/48213", "/tickets/{ticket_id}"),
        ("/health", "/health"),
    ],
)
def test_le_gabarit_est_complet_prefixe_du_paquet_compris(monkeypatch, caplog, demande, gabarit):
    """🔴 Lu en production : « GET /installation » pour `/admin/installation` (#3900)."""
    from app.main import app

    monkeypatch.setattr(R, "SEUIL_LENTE", 0.0)
    caplog.set_level(logging.WARNING, logger="hostachy.requetes")
    with TestClient(app) as client:
        caplog.clear()
        client.get(demande)
    lignes = [r.getMessage() for r in caplog.records if r.name == "hostachy.requetes"]
    assert any(ligne.startswith(f"Requête lente : GET {gabarit} →") for ligne in lignes), lignes
    assert "48213" not in "\n".join(lignes)


#: Ce que la boucle figée attend son vidage, au plus. Un vidage qui passerait par elle
#: n'arriverait jamais : la durée ne coûte qu'au défaut.
ATTENTE_AU_PLUS = 20.0


class _VidageDit(logging.Handler):
    """Le vidage, au moment où il s'écrit : `dit` se pose, et la boucle est relâchée."""

    def __init__(self) -> None:
        super().__init__()
        self.dit, self.texte = threading.Event(), ""

    def emit(self, record: logging.LogRecord) -> None:
        #  Un vidage qui ne nomme pas le gel du test vient d'une pause de la machine (#4091).
        if "attente_dans_le_fil_de_la_boucle" in record.getMessage():
            self.texte = record.getMessage()
            self.dit.set()


def test_la_boucle_figee_se_dit_pendant_le_gel(monkeypatch):
    """🔴 Le fait : la boucle bloquée, le vidage arrive AVANT la fin du blocage — c'est lui
    qui y met fin. Aucune durée n'est comparée : une machine lente ne le fait pas tomber."""
    monkeypatch.setattr(R, "SEUIL_FIGEE", 0.4)
    monkeypatch.setattr(R, "PAS", 0.05)
    vidage = _VidageDit()

    class Route:
        path = "/affaires/{affaire_id}"

    async def scenario() -> bool:
        async def send(_message):
            pass

        scope = {"type": "http", "method": "GET", "path": "/affaires/7", "route": Route()}
        with R.suivie(scope, send):
            await asyncio.sleep(0.2)  # le battement est posé, la garde tourne
            return attente_dans_le_fil_de_la_boucle(vidage.dit)

    journal = logging.getLogger("hostachy.requetes")
    journal.addHandler(vidage)
    try:
        dit_pendant_le_gel = asyncio.run(scenario())
    finally:
        journal.removeHandler(vidage)
    assert dit_pendant_le_gel, (
        f"boucle figée {ATTENTE_AU_PLUS:.0f} s sans que le fil de garde dise où elle attend : "
        "le vidage passe par la boucle, ou sa pile ne la montre pas"
    )
    assert "figée" in vidage.texte
    assert "GET /affaires/{affaire_id}" in vidage.texte and "/affaires/7" not in vidage.texte


def attente_dans_le_fil_de_la_boucle(relachee: threading.Event) -> bool:
    return relachee.wait(ATTENTE_AU_PLUS)


@pytest.mark.parametrize("silence", [0.0, 0.3])
def test_une_boucle_qui_bat_ne_se_vide_pas(monkeypatch, silence):
    monkeypatch.setattr(R, "SEUIL_FIGEE", 0.4)
    assert not R.a_vider(silence, None, 10.0)

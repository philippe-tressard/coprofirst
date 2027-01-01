"""Où commence une portée du tableau de télémétrie, et ce qu'on y lit (#4263).

Les évènements bruts vivent 30 jours GLISSANTS : le 30ᵉ jour et le mois précédent sont
entamés par la purge. Trois confusions donnaient des chiffres trop bas :

- le reste d'un mois entamé passait pour le mois entier (1 utilisateur pour 40 ; ce que
  compte un mois : `test_telemetrie_presence.py`) ;
- la colonne texte `jour` était comparée à un horodatage, ce qui écartait le 30ᵉ jour ;
- le minuit de Paris, non converti, écartait ses une ou deux premières heures.

Chaque lecture est faite à heure figée, l'hiver et l'été, juste après minuit et l'après-midi.
Les fenêtres évitent un changement d'heure : ce n'est pas ce qu'on mesure ici.
"""

from contextlib import contextmanager
from datetime import date, datetime, timedelta

import pytest

from app.models.core import RoleUtilisateur, TelemetryDaily, TelemetryEvent
from app.models.telemetrie import AudienceCanalJour
from app.utils import horloge
from sqlmodel import Session
from tests.aides_base import compte
from tests.aides_horloge import figer
from tests.aides_http import base_http, client_http

#: lecture (UTC, comme en base) → le 30ᵉ jour de Paris avant elle.
LECTURES = {
    "hiver_00h30": (datetime(2026, 12, 27, 23, 30), date(2026, 11, 28)),
    "hiver_14h": (datetime(2026, 12, 28, 13, 0), date(2026, 11, 28)),
    "ete_00h30": (datetime(2026, 7, 30, 22, 30), date(2026, 7, 1)),
    "ete_14h": (datetime(2026, 7, 31, 12, 0), date(2026, 7, 1)),
}
APRES_MINUIT = ["hiver_00h30", "ete_00h30"]


@contextmanager
def _tableau(monkeypatch, instant: datetime, lignes, comptes=(7, 8)):
    """L'administrateur lit à `instant`, sur une base qui ne porte que `lignes`."""
    with base_http() as moteur:
        #  Le jeton est émis AVANT de figer l'horloge : sinon il expire dans le passé.
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        figer(monkeypatch, instant)
        with Session(moteur) as s:
            for ident in comptes:
                compte(s, id=ident)
            for ligne in lignes:
                s.add(ligne)
            s.commit()

        def lire(adresse: str):
            reponse = http.get(f"/telemetry/{adresse}")
            assert reponse.status_code == 200, reponse.text
            return reponse.json()

        yield lire


def _vue(user_id, instant_utc: datetime) -> TelemetryEvent:
    return TelemetryEvent(user_id=user_id, page="/faq", cree_le=instant_utc)


def _agregat_du_jour(jour: date, total: int, uniques: int) -> list:
    """Ce que la nuit écrit d'un jour : la page, son total, et sa part par canal."""
    cle = jour.isoformat()
    commun = {"jour": cle, "total": total, "utilisateurs_uniques": uniques, "gestionnaire": False}
    return [
        TelemetryDaily(page="/faq", **commun),
        TelemetryDaily(page="__total__", **commun),
        AudienceCanalJour(jour=cle, page="/faq", canal="site", gestionnaire=False, vues=total),
    ]


@pytest.mark.parametrize("nom", LECTURES)
def test_la_vue_mois_commence_au_trentieme_jour_et_pas_avant(monkeypatch, nom):
    """Le 30ᵉ jour est au graphique, aux vues et aux canaux ; le 31ᵉ n'est nulle part."""
    instant, premier = LECTURES[nom]
    veille = premier - timedelta(days=1)
    lignes = _agregat_du_jour(premier, 12, 5) + _agregat_du_jour(veille, 100, 50)
    with _tableau(monkeypatch, instant, lignes) as lire:
        d = lire("dashboard?scope=mois")
    assert d["chart"] == [{"label": premier.isoformat()[5:], "total": 12, "uniques": 5}]
    assert d["kpi"]["vues"] == 12 and d["kpi"]["moy_vues_jour"] == 12.0
    assert d["kpi"]["jour_pointe"] == {"jour": premier.isoformat(), "uniques": 5}
    assert [c["vues"] for c in d["canaux"]] == [12]


@pytest.mark.parametrize("portee", ["mois", "annee", "total"])
def test_un_jour_entame_par_la_purge_se_lit_dans_son_agregat(monkeypatch, portee):
    """La nuit a retiré le début du 30ᵉ jour : ce qui en reste ne le compte plus."""
    instant, premier = LECTURES["hiver_14h"]
    lignes = [_vue(7, datetime(2026, 11, 28, 10)), *_agregat_du_jour(premier, 12, 5)]
    with _tableau(monkeypatch, instant, lignes) as lire:
        kpi = lire(f"dashboard?scope={portee}")["kpi"]
    record = kpi["jour_pointe" if portee == "mois" else "record_jour"]
    assert record == {"jour": "2026-11-28", "uniques": 5}


@pytest.mark.parametrize("nom", APRES_MINUIT)
def test_les_premieres_heures_du_trentieme_jour_comptent(monkeypatch, nom):
    """À 0 h 10 à Paris, ce jour-là a commencé ; à 23 h 50 la veille, non. Lu sur ce qui
    ne vient QUE des évènements : palmarès, `users-active`, visiteurs par canal."""
    instant, premier = LECTURES[nom]
    minuit = horloge.debut_du_jour_utc(premier)
    lignes = [
        _vue(7, minuit + timedelta(minutes=10)),
        _vue(8, minuit - timedelta(minutes=10)),
        *_agregat_du_jour(premier, 1, 1),
    ]
    with _tableau(monkeypatch, instant, lignes) as lire:
        d = lire("dashboard?scope=mois")
        actifs = lire("users-active")
    assert [u["user_id"] for u in actifs] == [7]
    assert [u["total"] for u in d["top_users"]] == [1]
    assert [c["visiteurs"] for c in d["canaux"]] == [1]
    assert [p["uniques"] for p in d["top_pages"]] == [1]


def test_les_moyennes_du_mois_portent_sur_les_jours_du_total(monkeypatch):
    """L'agrégat n'a pas encore aujourd'hui : ses vues ne se retranchent pas du total des
    jours finis, et ses utilisateurs n'entrent pas dans une moyenne qui ne le divise pas."""
    instant, _ = LECTURES["hiver_14h"]
    hier, ce_jour = datetime(2026, 12, 27, 10), datetime(2026, 12, 28, 10)
    lignes = [
        *_agregat_du_jour(date(2026, 12, 27), 10, 2),
        *(_vue(7, hier) for _ in range(5)),
        *(_vue(8, hier) for _ in range(3)),
        *(_vue(7, ce_jour) for _ in range(6)),
    ]
    with _tableau(monkeypatch, instant, lignes) as lire:
        kpi = lire("dashboard?scope=mois")["kpi"]
    #  Dix vues hier, dont huit rattachées à un compte.
    assert kpi["vues"] == 10 and kpi["vues_non_attribuees"] == 2
    assert kpi["moy_utilisateurs_jour"] == 2.0

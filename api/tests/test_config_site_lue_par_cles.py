"""La table `config_site` se lit par ses clés, jamais en entier pour quelques-unes (#3436).

`GET /config` — public, appelé par le rendu serveur de chaque page — chargeait toutes
les lignes, textes légaux compris, pour en publier une liste blanche. L'assistant IA,
WhatsApp et le journal des appels faisaient de même pour une poignée de clés.

## Ce que ce fichier tient

- `select(ConfigSite)` sans `.where(…)` ne s'écrit nulle part dans `app/`, hors
  `ENTIERES` (lu dans les deux sens : une entrée qui ne sert plus échoue) ;
- `GET /config` rend la même réponse qu'une lecture de toute la table, filtrée comme
  avant : aucune clé n'en sort, aucune n'y entre ;
- `lire_cles` lit ses clés ET ses préfixes, et pas plus.
"""

from __future__ import annotations

import ast

import pytest

from tests.aides_sources import modules_app

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

#: Les lectures de la table ENTIÈRE admises, par module, avec leur raison. Vide : la
#: seule lecture large, l'écran d'administration, filtre les textes légaux en SQL.
ENTIERES: dict[str, str] = {}


def lectures_entieres(source: str) -> list[int]:
    """Les lignes où `select(ConfigSite)` n'est pas aussitôt filtré par `.where`. PURE."""
    arbre = ast.parse(source)
    filtrees = {
        id(n.value)
        for n in ast.walk(arbre)
        if isinstance(n, ast.Attribute) and n.attr in ("where", "filter")
    }
    return sorted(
        n.lineno
        for n in ast.walk(arbre)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "select"
        and [a.id for a in n.args if isinstance(a, ast.Name)] == ["ConfigSite"]
        and id(n) not in filtrees
    )


def _lecteurs() -> dict[str, list[int]]:
    trouves = {}
    for module in modules_app():
        lignes = lectures_entieres(module.source)
        if lignes:
            trouves[module.rel] = lignes
    return trouves


def test_le_detecteur_distingue_la_lecture_entiere_de_la_lecture_par_cles():
    assert lectures_entieres("x = session.exec(select(ConfigSite)).all()") == [1]
    assert lectures_entieres("x = select(ConfigSite).order_by(ConfigSite.cle)") == [1]
    assert lectures_entieres("x = select(ConfigSite).where(ConfigSite.cle.in_(c))") == []
    assert lectures_entieres("x = select(Autre)") == []


def test_personne_ne_lit_la_table_entiere_pour_quelques_cles():
    lecteurs = _lecteurs()
    hors_liste = {rel: n for rel, n in lecteurs.items() if rel not in ENTIERES}
    assert not hors_liste, (
        f"`config_site` lue en entier : {hors_liste}. Lire les clés voulues par "
        "`utils/config_site.lire_cles(session, cles, prefixes=…)` (#3436) — ou déclarer "
        "la lecture dans `ENTIERES`, avec sa raison."
    )
    perimees = sorted(set(ENTIERES) - set(lecteurs))
    assert not perimees, f"`ENTIERES` déclare des lectures qui n'existent plus : {perimees}"


def test_lire_cles_rend_ses_cles_et_ses_prefixes_seulement(session):
    from app.models.core import ConfigSite
    from app.utils.config_site import lire_cles

    for cle in (
        "llm_actif",
        "llm_x_modele",
        "llmautre",
        "site_nom",
        "page_config_a",
        "pageXconfig",
    ):
        session.add(ConfigSite(cle=cle, valeur=cle.upper()))
    session.commit()

    assert lire_cles(session, {"site_nom"}, prefixes=("llm_",)) == {
        "site_nom": "SITE_NOM",
        "llm_actif": "LLM_ACTIF",
        "llm_x_modele": "LLM_X_MODELE",
    }
    #  Le `_` d'un préfixe est une lettre, jamais le joker de LIKE.
    assert lire_cles(session, (), prefixes=("page_config_",)) == {"page_config_a": "PAGE_CONFIG_A"}
    assert lire_cles(session, ()) == {}


def test_get_config_rend_ce_que_rendait_la_lecture_de_toute_la_table(monkeypatch):
    """La réponse publique ne change pas : ni clé qui sort, ni clé qui entre."""
    from sqlmodel import Session, select

    from app.models.core import ConfigSite
    from app.routers.config import _est_public
    from app.utils.config_publique import cles_calculees
    from app.utils.services import SERVICE_DECOR_FETES, cle_actif
    from app.utils.textes_legaux.relecture import TEXTES
    from tests.aides_http import base_http, client_http

    reglages = {
        "site_nom": "Résidence témoin",
        "login_sous_titre": "Bienvenue chez nous",
        "page_config_idees": '{"titre": "Idées"}',
        "pageXconfigYidees": "pas un préfixe",
        cle_actif(SERVICE_DECOR_FETES): "1",
        "smtp_password": "secret",
        "llm_actif": "1",
        next(iter(TEXTES)): "<p>Un long texte légal</p>",
    }
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        with Session(moteur) as s:
            s.add_all(ConfigSite(cle=c, valeur=v) for c, v in reglages.items())
            s.commit()
            toutes = {r.cle: r.valeur for r in s.exec(select(ConfigSite)).all()}
        reponse = http.get("/config")
    assert reponse.status_code == 200, reponse.text
    avant = {c: v for c, v in toutes.items() if _est_public(c)} | cles_calculees(toutes)
    assert reponse.json() == avant
    assert reponse.json()["site_nom"] == "Résidence témoin", "la mesure ne lit rien"


class _Lectures(dict):
    """Un dictionnaire qui note chaque clé qu'on lui demande."""

    def __init__(self):
        super().__init__()
        self.lues: set[str] = set()

    def get(self, cle, defaut=None):
        self.lues.add(cle)
        return super().get(cle, defaut)

    def __getitem__(self, cle):
        self.lues.add(cle)
        return super().__getitem__(cle)

    def __contains__(self, cle):
        self.lues.add(cle)
        return super().__contains__(cle)


def test_les_cles_calculees_ne_lisent_que_ce_que_get_config_charge():
    """Une clé lue par le calcul et oubliée de `CLES_LUES` serait toujours absente."""
    from app.routers.config import _PUBLIC_KEYS
    from app.utils.config_publique import CLES_LUES, cles_calculees

    reglages = _Lectures()
    cles_calculees(reglages)
    assert reglages.lues, "le calcul ne lit plus rien : la mesure est muette"
    hors = reglages.lues - CLES_LUES - _PUBLIC_KEYS
    assert not hors, f"`cles_calculees` lit {sorted(hors)} : les ajouter à `CLES_LUES`"

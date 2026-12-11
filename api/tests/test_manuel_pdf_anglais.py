"""Le manuel en PDF, en anglais (#3339).

Le manuel a deux documents, un par langue, aux mêmes ancres. Le PDF met en page
celui de la langue demandée : son corps vient du manuel anglais, et ce que le PDF
ajoute — garde, sommaire, mentions — passe par la section `documents` du
catalogue. Ce fichier tient les deux bouts : la composition ne laisse aucun
libellé français de la garde dans le document anglais, et la route transmet la
langue au rendu et nomme le fichier dans cette langue.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
from sqlmodel import Session

import app.routers.manuel as route_manuel
from app.models.core import ConfigSite
from app.utils import horloge
from app.utils import manuel_pdf as m
from app.utils.manuel_pdf import composer_html
from tests.aides_http import base_http, client_http

_RACINE = Path(__file__).resolve().parents[2]
_MANUEL_EN = _RACINE / "docs" / "manuel-utilisateur.en.html"


@pytest.fixture(scope="module")
def document() -> str:
    return composer_html(
        "Les Tilleuls",
        "https://exemple.test",
        logo_png=None,
        html_manuel=_MANUEL_EN.read_text(encoding="utf-8"),
        edite_le=date(2026, 12, 3),
        langue="en",
    )


def test_le_document_anglais_se_declare_en_anglais(document):
    assert '<html lang="en">' in document
    assert "<title>User manual — Les Tilleuls</title>" in document


@pytest.mark.parametrize(
    "anglais",
    ["User<br>manual", "Contents", "About this document", "Issued on", "Publisher"],
)
def test_la_garde_le_sommaire_et_les_mentions_sont_en_anglais(document, anglais):
    assert anglais in document


@pytest.mark.parametrize(
    "francais",
    ["Manuel<br>utilisateur", "Sommaire", "À propos de ce document", "Édité le", "Éditeur"],
)
def test_aucun_libelle_francais_du_pdf_ne_reste(document, francais):
    #  Le texte imprimé : ni les styles ni les commentaires, qui restent en
    #  français dans les deux documents et ne s'impriment pas.
    imprime = re.sub(r"<style>.*?</style>|<!--.*?-->", "", document, flags=re.S)
    assert francais not in imprime, f"« {francais} » est resté en français"


def test_le_sommaire_renvoie_au_manuel_anglais_en_ligne(document):
    assert "https://exemple.test" + m.CHEMINS_DU_MANUEL["en"] in document


def test_le_corps_vient_du_manuel_anglais(document):
    """Le corps est lu, pas rédigé : une phrase du manuel anglais s'y retrouve."""
    assert "The menu, screen by screen" in document
    assert "Le menu, écran par écran" not in document


# ── La route ─────────────────────────────────────────────────────────────────


@pytest.fixture
def anonyme():
    with base_http() as moteur:
        with Session(moteur) as s:
            s.add(ConfigSite(cle="site_nom", valeur="Les Tilleuls"))
            s.commit()
        http, _ = client_http(moteur, None)
        yield http


def _rendu_espion(monkeypatch) -> dict:
    recu: dict = {}

    def _rendu(**identite):
        recu.update(identite)
        return b"%PDF-1.7 essai"

    monkeypatch.setattr(route_manuel, "generer_manuel_pdf", _rendu)
    return recu


def test_la_route_compose_l_anglais_et_nomme_le_fichier_en_anglais(anonyme, monkeypatch):
    recu = _rendu_espion(monkeypatch)

    r = anonyme.get("/manuel/pdf", params={"langue": "en"})

    assert r.status_code == 200, r.text
    assert recu["langue"] == "en"
    jour = f"{horloge.aujourd_hui():%Y-%m-%d}"
    assert r.headers["content-disposition"] == (
        f'inline; filename="user-manual-les-tilleuls-{jour}.pdf"'
    )


def test_une_langue_inconnue_retombe_sur_celle_de_la_requete(anonyme, monkeypatch):
    """`?langue=de` n'existe pas : la langue de la requête décide (le français ici)."""
    recu = _rendu_espion(monkeypatch)

    r = anonyme.get("/manuel/pdf", params={"langue": "de"})

    assert r.status_code == 200, r.text
    assert recu["langue"] == "fr"
    assert "manuel-utilisateur-les-tilleuls" in r.headers["content-disposition"]

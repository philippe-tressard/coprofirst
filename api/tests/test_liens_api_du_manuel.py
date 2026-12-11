"""Les liens `/api/…` du manuel mènent à une route MONTÉE de l'API (#1070).

Le volet front des liens du manuel est mesuré dans un navigateur
(`front/e2e/liens-manuel.spec.ts`) ; celui-ci confronte les liens vers l'API à
la liste des routes que FastAPI sert réellement — pas à un grep des routeurs,
qui trouverait aussi une route jamais incluse (`test_routeurs_montes.py`).

⚠️ Les routes se lisent dans le schéma OpenAPI, jamais dans `app.routes` : cette
version de FastAPI y garde des nœuds de routeurs opaques, sans `path` — la
première version de ce test n'y voyait AUCUNE route (`test_demarrage.py`).
Caddy retire le préfixe `/api` : `/api/manuel/pdf` est la route `/manuel/pdf`.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from app.main import app

_DOCS = pathlib.Path(__file__).resolve().parents[2] / "docs"
#: Les deux langues du manuel (#3339).
MANUELS = (_DOCS / "manuel-utilisateur.html", _DOCS / "manuel-utilisateur.en.html")

_LIEN = re.compile(r'href="/api(/[^"#?]*)(?:\?([^"#]*))?')


@pytest.mark.parametrize("manuel", MANUELS, ids=lambda p: p.name)
def test_chaque_lien_api_du_manuel_est_une_route_montee(manuel):
    trouves = _LIEN.findall(manuel.read_text(encoding="utf-8"))
    liens = {chemin for chemin, _ in trouves}
    #  Cas zéro : le manuel propose le PDF à trois endroits.
    assert liens, "aucun lien /api/ lu dans le manuel — le motif ne lit plus rien"
    schema = app.openapi().get("paths", {})
    montees = set(schema)
    assert len(montees) > 180, "schéma OpenAPI incomplet — la comparaison ne mesurerait rien"
    manquantes = sorted(liens - montees)
    assert not manquantes, f"lien(s) du manuel vers une route API absente : {manquantes}"
    #  Un paramètre d'adresse (`?langue=en`, #3339) est un paramètre DÉCLARÉ de la
    #  route : FastAPI ignore sans un mot celui qu'il ne connaît pas.
    inconnus = []
    for chemin, requete in trouves:
        declares = {
            p["name"]
            for operation in schema[chemin].values()
            for p in operation.get("parameters", [])
            if p.get("in") == "query"
        }
        for nom, _, _ in (morceau.partition("=") for morceau in requete.split("&") if requete):
            if nom not in declares:
                inconnus.append(f"/api{chemin}?{nom}")
    assert not inconnus, f"paramètre(s) inconnu(s) de la route : {sorted(set(inconnus))}"


@pytest.mark.parametrize("manuel", MANUELS, ids=lambda p: p.name)
def test_le_pdf_propose_est_celui_de_la_langue_du_manuel(manuel):
    """Sans `?langue=`, la route prend la langue de la REQUÊTE : un appareil réglé en
    anglais qui lit le manuel français recevait le PDF anglais (revue de #3339)."""
    html = manuel.read_text(encoding="utf-8")
    langue = re.search(r'<html lang="(\w+)"', html).group(1)
    liens = re.findall(r'href="/api/manuel/pdf([^"#]*)"', html)
    assert liens, "aucun lien vers le PDF lu dans le manuel — le motif ne lit plus rien"
    autres = sorted({lien for lien in liens if lien != f"?langue={langue}"})
    assert not autres, f"lien(s) PDF hors de la langue du manuel ({langue}) : {autres}"

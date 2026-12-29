"""Toute route qui rend un PDF est bornée — en débit et en nombre simultané.

Un rendu occupe un cœur du Raspberry Pi de deux à vingt secondes. Le nombre SIMULTANÉ se
tient à un seul endroit (`process_isole.executer_isole`, `utils/tours`) ; le DÉBIT, sur
chaque route, relevée dans le code par ce qu'elle atteint — jamais par une liste de noms.
"""

from __future__ import annotations

import ast
import inspect

import pytest

from app.utils import tours
from app.utils.process_isole import executer_isole
from tests.aides_sources import module_app, routes_qui_atteignent

_LIMITE = "LIMITE_RENDU_PDF"

#: Les routes qui portent une AUTRE limite, ou aucune, et pourquoi. Une entrée qui n'atteint
#: plus un rendu, ou qui porte désormais la limite commune, échoue.
AUTRES = {
    ("routers/ma_fiche.py", "exporter_ma_fiche"): "LIMITE_DONNEES_PERSONNELLES",
    #  L'affiche de hall d'une actualité, que le conseil demande en la publiant : la limite
    #  freinerait la saisie de dossiers, dont presque aucun ne rend de PDF. Le tour suffit.
    ("routers/tickets/crud.py", "create_ticket"): None,
    ("routers/tickets/evolutions.py", "add_evolution"): None,
    ("routers/tickets/mise_a_jour.py", "update_ticket"): None,
    ("routers/bailleur/bienvenue.py", "publier_bienvenue"): None,
}


def _limites(rel: str, nom: str) -> list[str]:
    fonction = next(n for n in module_app(rel).arbre.body if getattr(n, "name", None) == nom)
    return [ast.unparse(d) for d in fonction.decorator_list if "limiter.limit" in ast.unparse(d)]


def test_toute_route_qui_rend_un_pdf_porte_sa_limite():
    routes = routes_qui_atteignent({"html_to_pdf"})
    assert len(routes) >= 13, "le relevé ne voit plus les rendus : il ne mesure plus rien"
    fautes = [
        f"{rel}::{nom} : {_limites(rel, nom)}"
        for rel, nom in routes
        if (attendue := AUTRES.get((rel, nom), _LIMITE)) is not None
        and _limites(rel, nom) != [f"limiter.limit({attendue})"]
    ]
    assert not fautes, "\n".join(fautes)
    assert not set(AUTRES) - set(routes), "une exception ne sert plus"
    assert not [r for r, limite in AUTRES.items() if limite is None and _limites(*r)]


def test_aucun_enfant_ne_demarre_hors_d_une_file():
    """`file` n'a pas de défaut : un moteur neuf nomme la sienne, ou ne démarre pas."""
    assert inspect.signature(executer_isole).parameters["file"].default is inspect.Parameter.empty
    with pytest.raises(KeyError):
        executer_isole("json", "dumps", 1, delai_s=5, nom="essai", file="inconnue")
    assert tours._etat.demandes == []


def test_un_rendu_attend_dans_la_file_des_pdf(monkeypatch):
    from app.utils import pdf_rendu, process_isole

    prises: list = []

    def executer(*_a):
        prises.extend(d.file for d in tours._etat.demandes if d.en_cours)
        return ("ok", b"%PDF", []), {}

    monkeypatch.setattr(process_isole, "_executer", executer)
    assert pdf_rendu.rendre_pdf("<p>x</p>") == b"%PDF"
    assert prises == [tours.PDF]

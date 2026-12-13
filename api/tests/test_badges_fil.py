"""Les badges du fil sont servis dans la langue du lecteur, avec leur teinte (#3325).

Les collecteurs posent leurs badges en français ; le point d'assemblage les traduit et
calcule leur teinte (`utils/badges_fil.servir`). La teinte se lisait au site sur le texte
(`badgeClass`, `flux.ts`) : servie en anglais, elle aurait tout passé en bleu.
"""

from __future__ import annotations

import ast
import pathlib
from datetime import datetime

import pytest

from app.routers.flux.schemas import FluxItem
from app.utils.badges_fil import servir, teinte_badge

_FLUX = pathlib.Path(__file__).resolve().parents[1] / "app" / "routers" / "flux"


@pytest.mark.parametrize(
    "type_carte, badge, teinte",
    [
        #  La règle de `badgeClass` (front/src/lib/flux.ts) avant #3325, cas par cas.
        ("idee", "Réalisée", "badge-green"),
        ("ticket_resolu", "Résolu", "badge-green"),
        ("ticket_ouvert", "urgent", "badge-red"),
        ("publication", "🔴 Urgent", "badge-red"),
        ("evenement", "En cours", "badge-orange"),
        ("ticket_ouvert", "Panne", "badge-orange"),
        ("sondage_clos", "Clôturé", "badge-gray"),
        ("ticket_ouvert", "#42", "badge-gray"),
        ("sondage_ouvert", "Sondage", "badge-purple"),
        ("idee", "Rejetée", "badge-blue"),
        ("annonce", "Disponible", "badge-blue"),
        ("publication", "📌 Épinglé", "badge-blue"),
    ],
)
def test_la_teinte_reprend_la_regle_du_site(type_carte, badge, teinte):
    assert teinte_badge(type_carte, badge) == teinte


def _item(type_carte: str, badges: list[str]) -> FluxItem:
    return FluxItem(type=type_carte, date=datetime(2026, 12, 13), titre="t", badges=badges)


def test_en_anglais_le_texte_change_et_la_teinte_reste():
    item = _item("evenement", ["En cours", "#12", "🗑️ Tri des déchets"])
    servir(item, "en")
    assert item.badges == ["In progress", "#12", "🗑️ Tri des déchets"]
    assert [e.teinte for e in item.etiquettes] == ["badge-orange", "badge-gray", "badge-blue"]
    assert [e.texte for e in item.etiquettes] == item.badges


def test_en_francais_rien_ne_change():
    item = _item("sondage_clos", ["Clôturé"])
    servir(item, "fr")
    assert item.badges == ["Clôturé"]
    assert item.etiquettes[0].teinte == "badge-gray"


def test_les_tables_de_badges_sont_tenues_par_le_catalogue():
    """Leur anglais, `test_messages_api.test_chaque_libelle_a_son_anglais` l'exige."""
    from tests.test_messages_api import TABLES_DE_LIBELLES

    for nom in ("LIBELLES_BADGE_ANNONCE", "LIBELLES_BADGE_IDEE", "LIBELLES_BADGE_FIL"):
        assert ("app.utils.badges_fil", nom) in TABLES_DE_LIBELLES, nom


def _badges_litteraux(source: str) -> list[str]:
    """Les chaînes écrites en dur dans un `badges=[…]` ou un `.append("…")` du fil."""
    trouves = []
    for noeud in ast.walk(ast.parse(source)):
        valeurs = []
        if isinstance(noeud, ast.keyword) and noeud.arg == "badges":
            valeurs = noeud.value.elts if isinstance(noeud.value, ast.List) else []
        elif (
            isinstance(noeud, ast.Call)
            and isinstance(noeud.func, ast.Attribute)
            and noeud.func.attr == "append"
            and isinstance(noeud.func.value, ast.Name)
            and noeud.func.value.id in {"badges", "marqueurs"}
        ):
            valeurs = noeud.args
        trouves += [v.value for v in valeurs if isinstance(v, ast.Constant)]
    return trouves


def test_le_detecteur_voit_un_badge_ecrit_en_dur():
    assert _badges_litteraux('FluxItem(badges=["En cours"])') == ["En cours"]
    assert _badges_litteraux('marqueurs.append("📌 Épinglé")') == ["📌 Épinglé"]
    assert _badges_litteraux('FluxItem(badges=[LIBELLES_BADGE_FIL["en_cours"], f"#{n}"])') == []


def test_aucun_collecteur_n_ecrit_un_badge_en_dur():
    """Un badge s'écrit dans les tables de `utils/badges_fil`, qui ont leur anglais."""
    fautes = {
        chemin.name: litteraux
        for chemin in sorted(_FLUX.glob("*.py"))
        if (litteraux := _badges_litteraux(chemin.read_text(encoding="utf-8")))
    }
    assert not fautes, f"Badges écrits en dur dans le fil (#3325) : {fautes}"

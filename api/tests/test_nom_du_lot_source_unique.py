"""Un lot se nomme par `utils/libelles_lot.nom_du_lot`, nulle part ailleurs (#3784).

Le parc des accès composait le nom d'un lot lui-même (`batiments.libelle_lot` :
type en majuscule initiale + numéro), sans langue — « Appartement 214 » à un lecteur
anglais — et autrement que le reste de l'application, qui dit « Logement 214 » (nature du
règlement, « Place 450 » pour un parking). Deux noms pour un lot, dont un français seul.

🔒 Deux gardes :

1. `libelle_lot` n'existe plus — ni définition, ni import, ni appel ;
2. aucune chaîne formatée ne compose le numéro d'un lot avec son type ou sa nature : la
   forme qui refait le nom d'un lot à côté de la porte. Les exceptions sont NOMMÉES, avec
   leur raison, et le contrôle échoue quand l'une cesse de servir (`standards/05` §7).

Puis le comportement : le parc servi en anglais ne rend aucun nom de lot français, et il
nomme le lot comme la fiche du lot le nomme.
"""

from __future__ import annotations

import ast
import re

import pytest
from sqlmodel import Session, select

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur, Telecommande, Vigik
from app.utils.libelles_lot import nom_du_lot
from tests.aides_base import rattacher_un_lot
from tests.aides_http import base_http, client_http
from tests.aides_sources import modules_app

_SOURCE = "utils/libelles_lot.py"

#: Ce qui dit « le type ou la nature d'un lot » dans une expression formatée.
_DIT_LE_TYPE = re.compile(r"(^|_)(type|nature)(_|$)|libelle_type|capitalize|nature_ou_type")

#: Les compositions qui ne NOMMENT pas un lot au sens de la porte, et pourquoi.
EXCEPTIONS = {
    "routers/lots_imports.py": (
        "ligne d'import : « Bât. 1 — 214 (Appartement) », le numéro puis le type entre "
        "parenthèses, pour retrouver la ligne d'un fichier de lots — pas le nom du lot"
    ),
}


def _numero_d_un_lot(expression: ast.AST) -> bool:
    return any(
        isinstance(a, ast.Attribute)
        and a.attr == "numero"
        and (
            (isinstance(a.value, ast.Name) and a.value.id in ("lot", "Lot"))
            or (isinstance(a.value, ast.Attribute) and a.value.attr == "lot")
        )
        for a in ast.walk(expression)
    )


def _dit_le_type(expression: ast.AST) -> bool:
    for a in ast.walk(expression):
        ident = a.id if isinstance(a, ast.Name) else a.attr if isinstance(a, ast.Attribute) else ""
        if ident and _DIT_LE_TYPE.search(ident):
            return True
    return False


def compositions(arbre: ast.AST) -> list[int]:
    """Les lignes des chaînes formatées qui posent le numéro d'un lot ET son type."""
    lignes = []
    for noeud in ast.walk(arbre):
        if not isinstance(noeud, ast.JoinedStr):
            continue
        valeurs = [v.value for v in noeud.values if isinstance(v, ast.FormattedValue)]
        if any(_numero_d_un_lot(v) for v in valeurs) and any(
            _dit_le_type(v) for v in valeurs if not _numero_d_un_lot(v)
        ):
            lignes.append(noeud.lineno)
    return lignes


def _noms_de_libelle_lot(arbre: ast.AST) -> list[int]:
    lignes = []
    for n in ast.walk(arbre):
        if isinstance(n, ast.FunctionDef) and n.name == "libelle_lot":
            lignes.append(n.lineno)
        elif isinstance(n, ast.Name) and n.id == "libelle_lot":
            lignes.append(n.lineno)
        elif isinstance(n, ast.alias) and n.name == "libelle_lot":
            lignes.append(n.lineno)
    return lignes


def test_libelle_lot_n_existe_plus():
    fautes = [
        f"app/{m.rel}:{ligne}"
        for m in modules_app("", minimum=100)
        for ligne in _noms_de_libelle_lot(m.arbre)
    ]
    assert not fautes, (
        "`libelle_lot` est retiré : nommer un lot par `libelles_lot.nom_du_lot(lot, langue)` :\n"
        + "\n".join(fautes)
    )


def test_aucune_composition_locale_du_nom_d_un_lot():
    fautes = [
        f"app/{m.rel}:{ligne}"
        for m in modules_app("", minimum=100)
        if m.rel != _SOURCE and m.rel not in EXCEPTIONS
        for ligne in compositions(m.arbre)
    ]
    assert not fautes, (
        "Le numéro d'un lot est composé avec son type à côté de la porte — "
        "`libelles_lot.nom_du_lot(lot, langue)`, ou une exception nommée ici :\n"
        + "\n".join(fautes)
    )


def test_chaque_exception_sert_encore():
    """Une exception qui ne sert plus est un oubli qui ressemble à une décision."""
    modules = {m.rel: m for m in modules_app("", minimum=100)}
    for rel, raison in EXCEPTIONS.items():
        assert raison.strip(), rel
        assert rel in modules, f"{rel} n'existe plus : retirer l'exception"
        assert compositions(modules[rel].arbre), f"{rel} ne compose plus un nom de lot : retirer"


def test_les_detecteurs_voient_la_forme_refusee():
    """Le contrôle refuse ce qu'il doit refuser — sinon il est vert par construction."""
    fautif = ast.parse(
        "a = f'{type_lot.capitalize()} {lot.numero}'\n"
        "b = f'{valeur(lot.type)} {ul.lot.numero}'\n"
        "c = f'{libelle_type_lot(lot.nature)} {lot.numero}'\n"
        "d = f'Lot {lot.numero}'\n"
        "e = f'{bat.numero} {t.type}'\n"
        "f = f'#{ticket.numero} {ticket.titre}'\n"
    )
    assert compositions(fautif) == [1, 2, 3]
    assert _noms_de_libelle_lot(ast.parse("from x import libelle_lot\nlibelle_lot(l)")) == [1, 2]
    assert not _noms_de_libelle_lot(ast.parse("nom_du_lot(l)"))


def test_la_porte_existe_et_repond():
    assert "def nom_du_lot" in next(m for m in modules_app("") if m.rel == _SOURCE).source


# ── Le comportement : la langue du lecteur, et un seul nom ─────────────────────────


def _parc(langue: str) -> tuple[dict, set[str]]:
    """Le parc des badges lu par le conseil — un Vigik sur un logement, une télécommande sur
    une place de parking — et les noms que la porte donne aux deux lots."""
    with base_http() as moteur:
        http, moi = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
        with Session(moteur) as s:
            logement = rattacher_un_lot(s, moi, numero="214")
            place = Lot(numero="450", type=TypeLot.parking, nature=NatureLot.parking)
            s.add(place)
            s.flush()
            s.add(Vigik(code="V-214", user_id=moi, lot_id=logement.id))
            s.add(Telecommande(code="T-450", user_id=moi, lot_id=place.id))
            s.commit()
            noms = {nom_du_lot(lot, langue) for lot in s.exec(select(Lot)).all()}
        vigik = http.get("/acces/admin/vigiks")
        telecommande = http.get("/acces/admin/telecommandes")
    assert vigik.status_code == telecommande.status_code == 200, (vigik.text, telecommande.text)
    return {
        "vigik": vigik.json()[0]["lot_libelle"],
        "telecommande": telecommande.json()[0]["lot_libelle"],
    }, noms


@pytest.mark.parametrize(
    ("langue", "attendu"),
    [
        ("fr", {"vigik": "Logement 214", "telecommande": "Place 450"}),
        ("en", {"vigik": "Dwelling 214", "telecommande": "Space 450"}),
    ],
)
def test_le_parc_nomme_le_lot_dans_la_langue_du_lecteur(langue, attendu):
    assert _parc(langue)[0] == attendu


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_parc_nomme_le_lot_comme_la_porte(langue):
    """Un seul nom : celui de `nom_du_lot`, celui de la fiche du lot et des charges."""
    lu, noms = _parc(langue)
    assert set(lu.values()) == noms

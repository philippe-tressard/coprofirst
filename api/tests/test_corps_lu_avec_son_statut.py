"""Un corps de réponse ne se lit pas à vide : un refus doit faire échouer l'assertion (#3313).

Le corps d'un refus est un dict d'une clé (`detail`) ou de deux (`code`, #3297). Lu
sans le statut de la réponse, il passe là où le test attendait une liste :

- `len(client.get(…).json()) == 1` le compte comme une liste d'un élément — un test
  du conseil a passé à vide ainsi jusqu'à 91c25e7f ;
- `assert client.get(…).json()` le trouve vrai, comme une liste non vide ;
- `x not in client.get(…).json()` et `client.get(…).json() != y` sont vrais aussi.

Le geste : garder la réponse, exiger son statut, puis lire le corps.

Restent permises les lectures directes qu'un refus fait échouer : un indice
(`["id"]`) lève une `KeyError`, une compréhension une `TypeError`, une égalité avec une
valeur littérale ne tient pas, `in` est faux (sauf pour `detail` et `code`, les clés
d'un refus, refusées aussi), et `not corps` aussi — un refus n'est jamais vide. Le
balayage ne lit que ces formes directes, dans les `test_*.py` de `api/tests` (aucun
sous-dossier n'en porte) : un corps rangé dans une variable sans statut lu lui échappe.
"""

from __future__ import annotations

import ast
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent
VERBES_HTTP = frozenset({"get", "post", "put", "patch", "delete"})
#: Les clés d'un corps de refus (#3297) : `in` les trouve dans un refus.
CLES_DU_REFUS = frozenset({"detail", "code"})


def _corps_d_un_appel(noeud: ast.AST) -> bool:
    """`<x>.<verbe>(…).json()` : le corps lu sans que la réponse soit gardée."""
    return (
        isinstance(noeud, ast.Call)
        and isinstance(noeud.func, ast.Attribute)
        and noeud.func.attr == "json"
        and isinstance(noeud.func.value, ast.Call)
        and isinstance(noeud.func.value.func, ast.Attribute)
        and noeud.func.value.func.attr in VERBES_HTTP
    )


def lectures_sans_statut(source: str) -> list[int]:
    """Les lignes où le corps d'un appel se lit d'une façon qu'un refus ne fait pas échouer."""
    lignes = []
    for noeud in ast.walk(ast.parse(source)):
        if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Name):
            fautif = (
                noeud.func.id == "len" and bool(noeud.args) and _corps_d_un_appel(noeud.args[0])
            )
        elif isinstance(noeud, ast.Compare):
            corps = any(_corps_d_un_appel(o) for o in (noeud.left, *noeud.comparators))
            vide = any(isinstance(op, (ast.NotIn, ast.NotEq)) for op in noeud.ops)
            cle_du_refus = (
                isinstance(noeud.left, ast.Constant)
                and noeud.left.value in CLES_DU_REFUS
                and any(isinstance(op, ast.In) for op in noeud.ops)
            )
            fautif = corps and (vide or cle_du_refus)
        elif isinstance(noeud, ast.Assert):
            vrais = noeud.test.values if isinstance(noeud.test, ast.BoolOp) else [noeud.test]
            fautif = any(_corps_d_un_appel(v) for v in vrais)
        else:
            fautif = False
        if fautif:
            lignes.append(noeud.lineno)
    return sorted(lignes)


def test_un_len_sur_le_corps_d_un_appel_est_refuse():
    assert lectures_sans_statut("assert len(c.get('/x').json()) == 1\n") == [1]
    assert lectures_sans_statut("assert {len(c.get(u).json()) for u in L} == {1}\n") == [1]
    assert lectures_sans_statut("assert len(c.post('/x', json={}).json()) == 2\n") == [1]


def test_une_lecture_vraie_sur_un_refus_est_refusee():
    assert lectures_sans_statut("assert c.get('/x').json()\n") == [1]
    assert lectures_sans_statut("assert ok and c.get('/x').json()\n") == [1]
    assert lectures_sans_statut("assert 'a' not in c.get('/x').json()\n") == [1]
    assert lectures_sans_statut("assert c.get('/x').json() != []\n") == [1]
    assert lectures_sans_statut("assert 'detail' in c.post('/x').json()\n") == [1]


def test_les_lectures_qu_un_refus_fait_echouer_restent_permises():
    source = (
        "r = c.get('/x')\n"
        "assert r.status_code == 200\n"
        "assert len(r.json()) == 1\n"
        "assert c.get('/x').json() == []\n"
        "assert c.get('/x').json()['id'] == 3\n"
        "assert [o['id'] for o in c.get('/x').json()] == [3]\n"
        "assert 'a' in c.get('/x').json()\n"
        "assert not c.delete('/x').json()\n"
        "assert 'a' not in c.get('/x').json()['ids']\n"
        "assert len(donnees.json()) == 1\n"
    )
    assert lectures_sans_statut(source) == []


def test_aucun_test_ne_compte_un_corps_sans_son_statut():
    fautes = [
        f"{chemin.name}:{ligne}"
        for chemin in sorted(TESTS.glob("test_*.py"))
        for ligne in lectures_sans_statut(chemin.read_text(encoding="utf-8"))
    ]
    assert not fautes, (
        "Un corps de réponse lu sans son statut, d'une façon qu'un refus fait passer à vide. "
        "Garder la réponse, exiger `status_code`, puis lire le corps (#3313) — " + ", ".join(fautes)
    )

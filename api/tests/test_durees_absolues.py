"""🔒 Un test ne compare pas une durée mesurée à quelques secondes (#4091).

« Moins d'une seconde » juge aussi la machine : le ramasse-miettes d'une suite entière
arrête le processus plus de 0,8 s au poste, davantage sur un runner. Une durée se juge par
`tests/aides_durees` — l'arrêt net d'une boucle, la croissance d'un coût —, ou contre un
délai que le défaut atteindrait et que rien d'autre n'approche (`DUREE_SURE`).

Ce qui se lit : un écart entre deux lectures d'horloge (`monotonic() - debut`), direct,
rangé dans un nom ou ajouté à une liste, comparé à un MAXIMUM. Un minimum
(`duree >= 0.25`) n'est pas concerné : une machine lente ne fait que l'allonger.
"""

from __future__ import annotations

import ast

from tests.aides_ast import affectations, ajouts, nom_appele
from tests.aides_sources import sources_api

#: Secondes. Près de quatre fois la plus longue pause relevée en CI (1,3 s).
DUREE_SURE = 5.0
#: La mesure elle-même : la seule à comparer des silences entre eux.
PORTE = "aides_durees.py"
HORLOGES = {"monotonic", "perf_counter", "time"}


def _nombre(noeud: ast.expr, constantes: dict[str, list[ast.expr]]) -> float | None:
    """La valeur d'un seuil : un nombre, une constante du module, ou leur calcul."""
    match noeud:
        case ast.Constant(value=int() | float() as valeur):
            return float(valeur)
        case ast.Name(id=nom) if len(constantes.get(nom, [])) == 1:
            return _nombre(constantes[nom][0], constantes)
        case ast.BinOp(left=gauche, op=ast.Mult() | ast.Div() as op, right=droite):
            a, b = _nombre(gauche, constantes), _nombre(droite, constantes)
            if a is None or not b:
                return None
            return a * b if isinstance(op, ast.Mult) else a / b
    return None


def durees_jugees(source: str) -> list[tuple[int, float | None]]:
    """PURE : les lignes qui bornent une durée mesurée par le HAUT, et le seuil — `None`
    s'il ne se lit pas."""
    arbre = ast.parse(source)
    constantes = affectations(arbre.body)
    trouvees = []
    for fonction in arbre.body:
        if not isinstance(fonction, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        noeuds = list(ast.walk(fonction))
        valeurs = affectations(noeuds)
        for nom, ajoutees in ajouts(noeuds).items():
            valeurs.setdefault(nom, []).extend(ajoutees)

        def lit(noeud: ast.expr, noms: set[str], appels: set[str]) -> bool:
            return any(
                (isinstance(n, ast.Name) and n.id in noms)
                or (isinstance(n, ast.Call) and nom_appele(n) in appels)
                for n in ast.walk(noeud)
            )

        instants = {
            nom
            for nom, vs in valeurs.items()
            if any(isinstance(v, ast.Call) and nom_appele(v) in HORLOGES for v in vs)
        }

        def est_une_duree(noeud: ast.expr, durees: set[str]) -> bool:
            return lit(noeud, durees, set()) or any(
                isinstance(n, ast.BinOp)
                and isinstance(n.op, ast.Sub)
                and lit(n.left, instants, HORLOGES)
                for n in ast.walk(noeud)
            )

        durees: set[str] = set()
        while neuves := {
            nom
            for nom, vs in valeurs.items()
            if nom not in durees and any(est_une_duree(v, durees) for v in vs)
        }:
            durees |= neuves
        for noeud in noeuds:
            if not isinstance(noeud, ast.Compare):
                continue
            termes = [noeud.left, *noeud.comparators]
            for gauche, op, droite in zip(termes, noeud.ops, termes[1:], strict=False):
                if isinstance(op, ast.Gt | ast.GtE):
                    gauche, droite = droite, gauche
                elif not isinstance(op, ast.Lt | ast.LtE):
                    continue
                if est_une_duree(gauche, durees):
                    trouvees.append((noeud.lineno, _nombre(droite, constantes)))
    return trouvees


def test_aucun_test_ne_juge_une_duree_courte():
    fautes, jugees = [], 0
    for chemin, source in sources_api("tests", minimum=300):
        if chemin.name == PORTE:
            continue
        for ligne, seuil in durees_jugees(source):
            jugees += 1
            if seuil is None or seuil < DUREE_SURE:
                fautes.append(f"{chemin.name}:{ligne} (seuil : {seuil})")
    assert jugees >= 5, f"{jugees} durée(s) relevée(s) : le contrôle ne lit plus rien"
    assert not fautes, (
        "Une durée mesurée se compare à un seuil court ou illisible : une pause de la "
        "machine ferait tomber ce test. Passer par `tests/aides_durees`.\n" + "\n".join(fautes)
    )


def test_le_controle_voit_les_formes_du_depot():
    """Celles qui étaient là avant #4091, et leurs inverses."""
    source = """
DELAI = 2.0
def direct():
    debut = time.perf_counter()
    assert time.perf_counter() - debut < 1
def nomme():
    debut = monotonic()
    duree = monotonic() - debut
    assert 0.15 <= duree < 10.0
def boucle():
    arrets = []
    def battre():
        precedent = time.monotonic()
        while True:
            maintenant = time.monotonic()
            arrets.append(maintenant - precedent)
    assert max(arrets, default=0.0) < DELAI / 2
def a_l_envers(limite):
    assert limite > time.monotonic() - T0
def minimum():
    assert time.monotonic() - T0 >= 0.25
def sans_horloge(a, b):
    assert a - b < 1
"""
    assert durees_jugees(source) == [(5, 1.0), (9, 10.0), (17, 1.0), (19, None)]

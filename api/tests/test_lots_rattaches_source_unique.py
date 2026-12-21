"""« Les lots d'un compte » s'écrivent UNE fois : `app/utils/lots_rattaches.py` (#3428).

## Le défaut (audit du 13/12/2026)

La source trie par `Lot.id` et ne rend chaque lot qu'une fois — `user_lot` n'a
aucune contrainte d'unicité sur (`user_id`, `lot_id`). Quatre modules avaient
réécrit la jointure sans tri ni dédoublonnage, parce que `lots_de` exigeait
l'objet `Utilisateur` et qu'ils n'avaient qu'un identifiant : le libellé des
accès (`routers/acces/vues.py`) aurait lu deux fois un lien en double, dans
l'ordre que la base rend.

## Ce que ce fichier refuse

Hors de la source, une jointure entre `Lot` et `UserLot` — `.join(UserLot, …Lot…)`
ou `.join(Lot, …UserLot…)` —, lue dans l'arbre syntaxique. Une exception se
déclare dans `EXCEPTIONS` avec sa raison, et le contrôle échoue si elle cesse de
servir.
"""

from __future__ import annotations

import ast

from tests.aides_sources import modules_app

SOURCE = "utils/lots_rattaches.py"

EXCEPTIONS: dict[str, str] = {
    "utils/liaisons_comptes.py": (
        "agrégat de TOUS les comptes à la fois — les types de lot de chacun, rangés "
        "dans un ensemble (dédoublonné par construction) : une requête pour la liste, "
        "pas « les lots d'un compte » ; lu par la liste des utilisateurs et par la fiche "
        "du conseil (#3780)"
    ),
}


def _noms(noeud: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(noeud) if isinstance(n, ast.Name)}


def jointures_lot_lien(source: str) -> list[int]:
    """Les lignes où `.join(…)` relie `Lot` et `UserLot`."""
    lignes = []
    for n in ast.walk(ast.parse(source)):
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr in ("join", "outerjoin")
            and n.args
        ):
            noms = set().union(*(_noms(a) for a in n.args))
            if {"Lot", "UserLot"} <= noms:
                lignes.append(n.lineno)
    return lignes


def _releve() -> dict[str, list[int]]:
    releve = {}
    for module in modules_app():
        if module.rel == SOURCE:
            continue
        lignes = jointures_lot_lien(module.source)
        if lignes:
            releve[module.rel] = lignes
    return releve


def test_la_source_est_lue():
    """Témoin : la source elle-même porte la jointure — sinon le motif ne voit rien."""
    source = next(m for m in modules_app() if m.rel == SOURCE)
    assert jointures_lot_lien(source.source), "jointure introuvable dans la source : INCONNU"


def test_les_lots_d_un_compte_ne_se_reecrivent_pas():
    fautes = [
        f"app/{rel}:{lignes}" for rel, lignes in sorted(_releve().items()) if rel not in EXCEPTIONS
    ]
    assert not fautes, (
        "Jointure Lot ⇄ UserLot hors de `utils/lots_rattaches.py` : passer par "
        "`lots_du_compte(session, user_id)` ou `rattachements_du_compte` (tri par lot, "
        "un lot une fois), ou déclarer l'exception dans EXCEPTIONS :\n" + "\n".join(fautes)
    )


def test_chaque_exception_sert_encore():
    releve = _releve()
    inutiles = [rel for rel in EXCEPTIONS if rel not in releve]
    assert not inutiles, f"exception(s) qui ne servent plus — les retirer : {inutiles}"


def test_le_releve_sait_refuser():
    source = (
        "select(Lot).join(UserLot, UserLot.lot_id == Lot.id)\n"
        "select(UserLot.user_id, Lot.type).join(Lot, Lot.id == UserLot.lot_id)\n"
        "select(Lot).join(Batiment, Batiment.id == Lot.batiment_id)\n"
        "', '.join(noms)\n"
    )
    assert jointures_lot_lien(source) == [1, 2]

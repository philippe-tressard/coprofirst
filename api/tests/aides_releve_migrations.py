"""Ce qu'une migration fait au schéma, lu sur son AST : les gestes que
`test_migrations_compatibles.py` juge. Les registres qui les admettent vivent dans
`aides_contractions.py`.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

#: Le SQL brut qui retire, renomme, change l'obligation d'une colonne ou pose une contrainte.
_SQL_DESTRUCTEUR = re.compile(
    r"\b(DROP\s+(TABLE|COLUMN)|RENAME\s+(TO|COLUMN)|(DROP|SET)\s+NOT\s+NULL|ADD\s+CONSTRAINT|"
    r"CREATE\s+UNIQUE\s+INDEX)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Geste:
    """Un geste de migration qui contracte le schéma, ou qui le serait par défaut."""

    geste: str  #: drop_table · drop_column · rename_table · renommer_colonne ·
    #: colonne_obligatoire (alter_column nullable=False) · colonne_facultative (nullable=True) ·
    #: contrainte (posée sur une table qui existe ; un index unique, une clé étrangère en sont) ·
    #: cle_sans_suite (clé étrangère vers une table servie, sans `ondelete`) ·
    #: ajout_sans_defaut · sql
    cible: str | None  #: `table` ou `table.colonne` ; None quand elle ne se lit pas
    ligne: int


def _constantes(arbre: ast.Module) -> dict[str, str]:
    """Les chaînes posées au niveau du module : `TABLE = "evenement"`."""
    return {
        cible.id: noeud.value.value
        for noeud in arbre.body
        if isinstance(noeud, ast.Assign)
        and isinstance(noeud.value, ast.Constant)
        and isinstance(noeud.value.value, str)
        for cible in noeud.targets
        if isinstance(cible, ast.Name)
    }


def _texte(noeud: ast.expr | None, constantes: dict[str, str]) -> str | None:
    """La valeur d'un argument littéral ou d'une constante du module, sinon None."""
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
        return noeud.value
    if isinstance(noeud, ast.Name):
        return constantes.get(noeud.id)
    if isinstance(noeud, ast.JoinedStr):  # f"{TABLE}.id"
        morceaux = [
            _texte(m.value if isinstance(m, ast.FormattedValue) else m, constantes)
            for m in noeud.values
        ]
        return None if None in morceaux else "".join(morceaux)
    return None


def _mot_cle(appel: ast.Call, nom: str) -> ast.expr | None:
    return next((k.value for k in appel.keywords if k.arg == nom), None)


def _arg(appel: ast.Call, rang: int, nom: str) -> ast.expr | None:
    return appel.args[rang] if len(appel.args) > rang else _mot_cle(appel, nom)


def _colonne_sans_defaut(colonne: ast.expr | None) -> bool:
    """`sa.Column(..., nullable=False)` sans `server_default` ni clé primaire."""
    if not isinstance(colonne, ast.Call):
        return False
    nullable = _mot_cle(colonne, "nullable")
    obligatoire = isinstance(nullable, ast.Constant) and nullable.value is False
    return (
        obligatoire
        and _mot_cle(colonne, "server_default") is None
        and _mot_cle(colonne, "primary_key") is None
    )


def _joindre(table: str | None, colonne: str | None) -> str | None:
    return f"{table}.{colonne}" if table and colonne else None


def _colonnes(noeud: ast.expr | None, constantes) -> list[str | None]:
    return [_texte(e, constantes) for e in noeud.elts] if isinstance(noeud, ast.List) else []


#: Ce qui resserre une table servie, et le rang de ses colonnes parmi les arguments d'`op`. Un
#: CHECK porte une condition, pas des colonnes : un vide ne l'en dispense pas.
_CONTRAINTES = {
    "create_check_constraint": None,
    "create_unique_constraint": (2, "columns"),
    "create_index": (2, "columns"),
    "create_foreign_key": (3, "local_cols"),
}


def _contrainte(appel: ast.Call, nom: str, table_du_lot, constantes, neufs) -> Geste | None:
    """La contrainte que l'ancien code peut heurter ; rien s'il ne le peut pas : table créée
    ici, ou colonne ajoutée ici sans valeur par défaut — il la laisse vide, et un vide n'est ni
    un doublon ni une référence."""
    unique = _mot_cle(appel, "unique")
    if nom == "create_index" and (
        unique is None or (isinstance(unique, ast.Constant) and not unique.value)
    ):
        return None
    #  Le nom vient en premier dans les deux formes ; la table, ensuite, hors d'un lot.
    cle_table = "source_table" if nom == "create_foreign_key" else "table_name"
    ou = table_du_lot or _texte(_arg(appel, 1, cle_table), constantes)
    libre = ou in neufs
    if place := _CONTRAINTES[nom]:
        rang = place[0] - (1 if table_du_lot else 0)
        colonnes = _colonnes(_arg(appel, rang, place[1]), constantes)
        libre = libre or any(_joindre(ou, c) in neufs for c in colonnes)
    geste = "contrainte"
    if libre:
        #  Rien à y écrire pour l'ancien code ; reste la ligne désignée, qu'il peut supprimer.
        parent = _texte(_arg(appel, 1 if table_du_lot else 2, "referent_table"), constantes)
        if nom != "create_foreign_key" or parent in neufs or _a_une_suite(appel):
            return None
        geste = "cle_sans_suite"
    cle_nom = "index_name" if nom == "create_index" else "constraint_name"
    contrainte = _texte(_arg(appel, 0, cle_nom), constantes)
    return Geste(geste, _joindre(ou, contrainte), appel.lineno)


def _a_une_suite(appel: ast.Call) -> bool:
    """La clé dit-elle ce que devient sa ligne quand celle qu'elle désigne disparaît ?"""
    suite = _mot_cle(appel, "ondelete")
    return (
        isinstance(suite, ast.Constant)
        and isinstance(suite.value, str)
        and suite.value.upper() in ("CASCADE", "SET NULL", "SET DEFAULT")
    )


def _cles_en_ligne(arbre: ast.Module, a_ignorer, lots, constantes, neufs) -> list[Geste]:
    """Les clés écrites dans une colonne ou une table (`ForeignKey`, `ForeignKeyConstraint`), où
    qu'elles soient — une aide de la migration comprise : leur colonne ne se lit alors pas."""
    porteurs: dict[int, str | None] = {}
    for appel in ast.walk(arbre):
        if not isinstance(appel, ast.Call) or not isinstance(appel.func, ast.Attribute):
            continue
        if appel.func.attr not in ("create_table", "add_column"):
            continue
        table = lots.get(id(appel)) or _texte(_arg(appel, 0, "table_name"), constantes)
        for colonne in ast.walk(appel):
            if isinstance(colonne, ast.Call) and _nom_appele(colonne) == "Column":
                nom = _texte(_arg(colonne, 0, "name"), constantes)
                porteurs |= {id(n): _joindre(table, nom) for n in ast.walk(colonne)}
            elif isinstance(colonne, ast.Call) and _nom_appele(colonne) == "ForeignKeyConstraint":
                noms = _colonnes(_arg(colonne, 0, "columns"), constantes) or [None]
                porteurs[id(colonne)] = _joindre(table, noms[0])
    gestes = []
    for cle in ast.walk(arbre):
        if not isinstance(cle, ast.Call) or id(cle) in a_ignorer or _a_une_suite(cle):
            continue
        if _nom_appele(cle) == "ForeignKey":
            vers = _texte(_arg(cle, 0, "column"), constantes)
        elif _nom_appele(cle) == "ForeignKeyConstraint":
            vers = (_colonnes(_arg(cle, 1, "refcolumns"), constantes) or [None])[0]
        else:
            continue
        if vers is None or vers.rpartition(".")[0] not in neufs:
            gestes.append(Geste("cle_sans_suite", porteurs.get(id(cle)), cle.lineno))
    return gestes


def _nom_appele(appel: ast.Call) -> str | None:
    f = appel.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None


def _neuf(appel: ast.Call, table_du_lot: str | None, constantes) -> str | None:
    """La table créée, ou la colonne ajoutée sans valeur par défaut, par cet appel."""
    nom = appel.func.attr if isinstance(appel.func, ast.Attribute) else None
    if nom == "create_table":
        return _texte(_arg(appel, 0, "table_name"), constantes)
    if nom != "add_column":
        return None
    colonne = _arg(appel, 0 if table_du_lot else 1, "column")
    if not isinstance(colonne, ast.Call) or _mot_cle(colonne, "server_default") is not None:
        return None
    ou = table_du_lot or _texte(_arg(appel, 0, "table_name"), constantes)
    return _joindre(ou, _texte(_arg(colonne, 0, "name"), constantes))


def _geste_d_un_appel(
    appel: ast.Call, table_du_lot: str | None, constantes, neufs: set[str | None]
) -> Geste | None:
    """Le geste d'un appel `op.x(...)`, ou `lot.x(...)` dans un `batch_alter_table`."""
    if not isinstance(appel.func, ast.Attribute):
        return None
    nom, ligne = appel.func.attr, appel.lineno
    #  Dans un lot (`batch_alter_table`), la table est celle du `with` et la
    #  colonne vient en premier ; avec `op`, la table vient en premier.
    decalage = 0 if table_du_lot else 1

    def table() -> str | None:
        return table_du_lot or _texte(_arg(appel, 0, "table_name"), constantes)

    def colonne() -> str | None:
        return _texte(_arg(appel, decalage, "column_name"), constantes)

    if nom == "drop_table" and not table_du_lot:
        return Geste("drop_table", table(), ligne)
    if nom == "rename_table" and not table_du_lot:
        return Geste("rename_table", _texte(_arg(appel, 0, "old_table_name"), constantes), ligne)
    if nom in _CONTRAINTES:
        return _contrainte(appel, nom, table_du_lot, constantes, neufs)
    if nom == "drop_column":
        return Geste("drop_column", _joindre(table(), colonne()), ligne)
    if nom == "alter_column":
        if _mot_cle(appel, "new_column_name") is not None:
            return Geste("renommer_colonne", _joindre(table(), colonne()), ligne)
        nullable = _mot_cle(appel, "nullable")
        if isinstance(nullable, ast.Constant) and nullable.value is False:
            return Geste("colonne_obligatoire", _joindre(table(), colonne()), ligne)
        if isinstance(nullable, ast.Constant) and nullable.value is True:
            return Geste("colonne_facultative", _joindre(table(), colonne()), ligne)
    if nom == "add_column" and _colonne_sans_defaut(_arg(appel, decalage, "column")):
        nom_colonne = _texte(_arg(_arg(appel, decalage, "column"), 0, "name"), constantes)
        return Geste("ajout_sans_defaut", _joindre(table(), nom_colonne), ligne)
    return None


def gestes_contractants(source: str) -> list[Geste]:
    """Les gestes d'une migration qui contractent le schéma, hors `downgrade()`."""
    arbre = ast.parse(source)
    constantes = _constantes(arbre)
    a_ignorer = {
        id(n)
        for f in arbre.body
        if isinstance(f, ast.FunctionDef) and f.name == "downgrade"
        for n in ast.walk(f)
    }
    #  Le nom lié par chaque `with op.batch_alter_table("t") as lot:` → sa table.
    lots: dict[int, str | None] = {}
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.With):
            for item in noeud.items:
                appel = item.context_expr
                if (
                    isinstance(appel, ast.Call)
                    and isinstance(appel.func, ast.Attribute)
                    and appel.func.attr == "batch_alter_table"
                    and isinstance(item.optional_vars, ast.Name)
                ):
                    table = _texte(_arg(appel, 0, "table_name"), constantes)
                    for n in ast.walk(noeud):
                        if (
                            isinstance(n, ast.Call)
                            and isinstance(n.func, ast.Attribute)
                            and isinstance(n.func.value, ast.Name)
                            and n.func.value.id == item.optional_vars.id
                        ):
                            lots[id(n)] = table or "?"
    neufs = {
        _neuf(n, lots.get(id(n)), constantes)
        for n in ast.walk(arbre)
        if isinstance(n, ast.Call) and id(n) not in a_ignorer
    } - {None}
    gestes = _cles_en_ligne(arbre, a_ignorer, lots, constantes, neufs)
    for noeud in ast.walk(arbre):
        if id(noeud) in a_ignorer:
            continue
        if isinstance(noeud, ast.Call):
            geste = _geste_d_un_appel(noeud, lots.get(id(noeud)), constantes, neufs)
            if geste:
                gestes.append(geste)
        elif (
            isinstance(noeud, ast.Constant)
            and isinstance(noeud.value, str)
            and _SQL_DESTRUCTEUR.search(noeud.value)
        ):
            gestes.append(Geste("sql", None, noeud.lineno))
    return sorted(gestes, key=lambda g: g.ligne)

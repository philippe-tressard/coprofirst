"""Aucune requête SQL n'échoue en silence (#3254).

`_run_category_migrations` (`database.py`) jouait trois `UPDATE` au démarrage sous un
`except Exception: pass`. Écrite pour SQLite (`surcharge_autorisee = 1`), elle échouait
à CHAQUE démarrage sur PostgreSQL depuis le retrait de SQLite (#2004, 16/10/2026) : la
transaction était annulée, et rien ne le disait — seul le journal du serveur de base en
gardait un ERROR, qui faussait le « 0 ERROR » des post-checks. Six semaines sans un mot.

La règle : un bloc `try` qui parle à la base (`execute`, `exec`, `commit`, `connect`…)
n'a pas de clause LARGE (`except:`, `Exception`, `BaseException`) dont le corps se tait
(`pass` ou `...`). Il journalise, il relève l'erreur, ou il attrape l'exception PRÉCISE
qu'il attend. Une clause étroite (`ValueError`, `OSError`) n'est pas visée : elle dit
déjà ce qu'elle tolère.

Une exception se déclare dans `EXCEPTIONS`, avec sa raison ; le test échoue si l'une
cesse de servir. Le balayage lit tout `app/`, pas seulement le démarrage : un SQL avalé
dans une tâche planifiée se tait de la même façon.

Limite connue : `contextlib.suppress(Exception)` et une clause qui ne fait que
`return` ne sont pas lus — aucun site n'en porte autour d'un SQL au 02/12/2026.
"""

import ast

from tests.aides_sources import PLANCHER_APP, modules_app

#: Les méthodes qui parlent à la base. `rollback` n'y est pas : l'annulation de
#: secours dans un `except` est un geste de nettoyage, pas une requête.
APPELS_SQL = frozenset(
    {
        "execute",
        "exec",
        "exec_driver_sql",
        "commit",
        "connect",
        "scalar",
        "scalars",
        "flush",
    }
)

#: Les noms d'exception qui attrapent tout.
LARGES = frozenset({"Exception", "BaseException"})

#: `(module relatif à app/, fonction)` → raison. Vide au 02/12/2026.
EXCEPTIONS: dict[tuple[str, str], str] = {}


def _est_large(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return True
    types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(isinstance(t, ast.Name) and t.id in LARGES for t in types)


def _se_tait(handler: ast.ExceptHandler) -> bool:
    return all(
        isinstance(i, ast.Pass) or (isinstance(i, ast.Expr) and isinstance(i.value, ast.Constant))
        for i in handler.body
    )


def _parle_a_la_base(bloc: list[ast.stmt]) -> bool:
    for instruction in bloc:
        for noeud in ast.walk(instruction):
            if (
                isinstance(noeud, ast.Call)
                and isinstance(noeud.func, ast.Attribute)
                and noeud.func.attr in APPELS_SQL
            ):
                return True
    return False


def sql_avales(arbre: ast.AST) -> list[tuple[str, int]]:
    """`(fonction englobante, ligne de la clause)` de chaque SQL avalé en silence."""
    trouves: list[tuple[str, int]] = []

    def visiter(noeud: ast.AST, fonction: str) -> None:
        for enfant in ast.iter_child_nodes(noeud):
            nom = (
                enfant.name
                if isinstance(enfant, (ast.FunctionDef, ast.AsyncFunctionDef))
                else fonction
            )
            if isinstance(enfant, ast.Try) and _parle_a_la_base(enfant.body):
                for handler in enfant.handlers:
                    if _est_large(handler) and _se_tait(handler):
                        trouves.append((nom, handler.lineno))
            visiter(enfant, nom)

    visiter(arbre, "<module>")
    return trouves


def _releve() -> dict[tuple[str, str], list[int]]:
    releve: dict[tuple[str, str], list[int]] = {}
    for module in modules_app(minimum=PLANCHER_APP):
        for fonction, ligne in sql_avales(module.arbre):
            releve.setdefault((module.rel, fonction), []).append(ligne)
    return releve


def test_aucun_sql_avale_en_silence():
    fautifs = [
        f"app/{rel}:{lignes[0]} ({fonction})"
        for (rel, fonction), lignes in sorted(_releve().items())
        if (rel, fonction) not in EXCEPTIONS
    ]
    assert not fautifs, (
        "Une requête SQL échoue ici sans un mot — `except Exception: pass` (#3254). "
        "Journaliser (`logger.warning`), relever l'erreur, ou attraper l'exception précise "
        "attendue ; sinon déclarer l'exception dans EXCEPTIONS avec sa raison :\n  "
        + "\n  ".join(fautifs)
    )


def test_exceptions_encore_utiles():
    releve = _releve()
    perimees = [
        f"app/{rel} ({fonction})" for rel, fonction in EXCEPTIONS if (rel, fonction) not in releve
    ]
    assert not perimees, f"Exception(s) qui ne servent plus, à retirer : {perimees}"


# ── Le contrôle lui-même : il refuse le cas fautif, il laisse passer les bons ──


_FAUTIF = """
def aligner():
    with moteur().connect() as conn:
        try:
            conn.execute(text("UPDATE t SET b = 1"))
            conn.commit()
        except Exception:  # noqa: BLE001
            pass
"""

_FAUTIF_NU = """
def lire():
    try:
        session.exec(select(T))
    except:
        ...
"""

_JOURNALISE = """
def aligner():
    try:
        conn.execute(text("UPDATE t SET b = TRUE"))
    except Exception as exc:
        logger.warning("échec : %s", exc)
"""

_ETROIT = """
def lire():
    try:
        conn.execute(text("SELECT 1"))
    except ValueError:
        pass
"""

_SANS_SQL = """
def fermer():
    try:
        boite.logout()
    except Exception:
        pass
"""


def test_le_controle_refuse_le_cas_de_3254():
    assert sql_avales(ast.parse(_FAUTIF)) == [("aligner", 7)]
    assert sql_avales(ast.parse(_FAUTIF_NU)) == [("lire", 5)]


def test_le_controle_laisse_passer_les_bons_cas():
    for source in (_JOURNALISE, _ETROIT, _SANS_SQL):
        assert sql_avales(ast.parse(source)) == []

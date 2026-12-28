"""Un nom de module d'`app/` que rien n'appelle se retire (#3434, `standards/02` §5).

Les routes et les schémas avaient leur balayage (`test_endpoints_orphelins.py`,
`test_schemas_morts.py`) ; les fonctions et les constantes, non. Le 13/12/2026, dix
noms n'avaient aucune référence, deux constantes `TACHE` étaient retapées en littéral
à côté d'elles, et trois fonctions n'étaient appelées que par leur test — l'une
(`etage_effectif`) disait « l'étage à AFFICHER » alors que l'affichage servi portait
sa propre préséance (`utils/logement.py`).

Deux refus :

1. un nom défini au niveau d'un module d'`app/` qui n'est référencé nulle part —
   ni dans `app/`, ni dans les tests, ni dans un script ou une migration ;
2. une FONCTION que seuls les tests appellent : un test vert ne prouve alors aucun
   comportement servi. Une constante lue par les tests seuls est un registre qu'ils
   tiennent par dessein, et n'est pas jugée ici.

Ce qui se lit : un nom, un attribut, un import, ou une chaîne qui est un
identifiant (`getattr`, une tâche nommée). Une fonction ou une classe DÉCORÉE
(route, validateur, fixture) est appelée par son décorateur et n'est pas jugée.
Les exceptions se déclarent avec leur raison ; une exception qui ne sert plus échoue.
"""

from __future__ import annotations

import ast
import collections

from tests.aides_sources import modules_app
from tests.conftest import fichiers_versionnes

NOM_DU_FICHIER = "test_noms_morts.py"

#: (module relatif à `app/`, nom) → pourquoi rien ne l'appelle.
MORTS_ADMIS: dict[tuple[str, str], str] = {
    ("utils/stockage.py", "Stockage"): (
        "le protocole qu'un second stockage devra offrir ; `StockageDisque` le réalise"
    ),
    ("utils/textes_legaux/traductions.py", "lignes_a_inscrire"): (
        "l'outil de la relecture juridique, lancé à la main (sa docstring dit comment)"
    ),
}

#: (module relatif à `app/`, fonction) → pourquoi seuls les tests l'appellent.
LUS_PAR_LES_TESTS: dict[tuple[str, str], str] = {
    ("auth/empreinte_jeton.py", "est_empreinte"): (
        "la preuve, lue en base par les tests de sécurité, qu'un jeton est stocké haché"
    ),
    ("contrat/circulation.py", "ruptures"): (
        "le contrôle du contrat figé des apps publiées, que sa CI joue par son test"
    ),
    ("contrat/circulation.py", "envois_perdus"): (
        "le contrôle de ce que les apps publiées envoient, que sa CI joue par son test"
    ),
    ("contrat/versions_minimales.py", "sorties_non_prouvees"): (
        "le contrôle des versions minimales des apps, que sa CI joue par son test"
    ),
    ("dialecte.py", "retirer_schemas_jetables_perimes"): (
        "le ménage des schémas jetables, que le conftest appelle au démarrage de la suite"
    ),
    ("utils/fiche_arrivant_css.py", "place_nom"): (
        "la largeur nominale d'un nom, que les tests de la fiche arrivant mesurent"
    ),
    ("utils/manuel_pdf.py", "sommaire"): (
        "les titres du manuel en liste, pour que ses tests se lisent (sa docstring)"
    ),
    ("utils/reglages_carte.py", "ecarts_d_acces"): (
        "le contrôle de la carte des réglages contre les routes, joué par son test"
    ),
}


def references(arbre: ast.AST) -> collections.Counter:
    """Les noms qu'un module lit : nom, attribut, import, chaîne-identifiant."""
    vus: collections.Counter = collections.Counter()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Name):
            vus[n.id] += 1
        elif isinstance(n, ast.Attribute):
            vus[n.attr] += 1
        elif isinstance(n, ast.alias):
            vus[n.name.rsplit(".", 1)[-1]] += 1
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier():
            vus[n.value] += 1
    return vus


def definitions(arbre: ast.Module) -> list[tuple[str, str]]:
    """(nom, nature) de chaque nom défini au niveau du module : `fonction`, `classe`
    ou `valeur` (une affectation)."""
    noms = []
    for n in arbre.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.decorator_list:
            noms.append((n.name, "fonction"))
        elif isinstance(n, ast.ClassDef) and not n.decorator_list:
            noms.append((n.name, "classe"))
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            cibles = n.targets if isinstance(n, ast.Assign) else [n.target]
            noms += [(c.id, "valeur") for c in cibles if isinstance(c, ast.Name)]
    return [(nom, nature) for nom, nature in noms if not nom.startswith("__")]


def juger(modules, tests, autres) -> tuple[list, list]:
    """(noms morts, fonctions lues par les tests seuls) — `modules` : (rel, arbre)."""
    dans_app: collections.Counter = collections.Counter()
    affectes: collections.Counter = collections.Counter()
    for _, arbre in modules:
        dans_app += references(arbre)
        #  Une affectation de module est elle-même un `Name` : elle ne se compte pas.
        affectes.update(nom for nom, nature in definitions(arbre) if nature == "valeur")
    lus_ailleurs = sum((references(a) for a in autres), collections.Counter())
    lus_par_tests = sum((references(a) for a in tests), collections.Counter())
    morts, tests_seuls = [], []
    for rel, arbre in modules:
        for nom, nature in definitions(arbre):
            if dans_app[nom] - affectes[nom] + lus_ailleurs[nom] > 0:
                continue
            if not lus_par_tests[nom]:
                morts.append((rel, nom))
            elif nature == "fonction":
                tests_seuls.append((rel, nom))
    return morts, tests_seuls


def _arbres(chemins) -> list[ast.Module]:
    return [ast.parse(c.read_text(encoding="utf-8")) for c in chemins]


def test_aucun_nom_d_app_n_est_mort():
    modules = [(m.rel, m.arbre) for m in modules_app()]
    #  Sans ce fichier : ses tables d'exceptions nomment les noms qu'elles excusent.
    tests = _arbres(c for c in fichiers_versionnes("api/tests/*.py") if c.name != NOM_DU_FICHIER)
    autres = _arbres(
        c
        for c in fichiers_versionnes("*.py")
        if not c.as_posix().split("/api/", 1)[-1].startswith(("app/", "tests/"))
    )
    assert len(tests) > 400 and autres, "la portée ne lit plus les tests ni les scripts"
    morts, tests_seuls = juger(modules, tests, autres)
    refuses = [f"{r}:{n} — appelé nulle part" for r, n in morts if (r, n) not in MORTS_ADMIS]
    refuses += [
        f"{r}:{n} — appelé par les tests seuls"
        for r, n in tests_seuls
        if (r, n) not in LUS_PAR_LES_TESTS
    ]
    assert not refuses, (
        "Retirer ces noms, les brancher là où leur règle est réécrite, ou déclarer pourquoi "
        "(#3434) :\n" + "\n".join(refuses)
    )
    perimees = (set(MORTS_ADMIS) - set(morts)) | (set(LUS_PAR_LES_TESTS) - set(tests_seuls))
    assert not perimees, f"Exceptions qui ne servent plus : {sorted(perimees)}"


def test_le_controle_voit_un_mort_et_une_fonction_de_test():
    """Témoin : un nom sans appel, une fonction que seul un test lit, et ce qui vit."""
    module = ast.parse(
        "TACHE = 'x'\n"
        "VIVANTE = 1\n"
        "def morte():\n    return VIVANTE\n"
        "def de_test():\n    pass\n"
        "@routeur.get('/')\ndef route():\n    pass\n"
        "def par_son_nom():\n    pass\n"
        "TACHES = {'par_son_nom': 1}\n"
        "REGISTRE = {}\n"
    )
    tests = [ast.parse("from app.m import de_test, REGISTRE\nde_test()\nREGISTRE\n")]
    autres = [ast.parse("TACHES\n")]
    morts, tests_seuls = juger([("m.py", module)], tests, autres)
    assert morts == [("m.py", "TACHE"), ("m.py", "morte")]
    assert tests_seuls == [("m.py", "de_test")]

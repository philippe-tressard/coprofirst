"""Le code de test ne se recopie pas plus que le code de l'application (#1495).

## Le défaut (audit du 30/09/2026)

Six relectures de `api/tests/` ont trouvé les mêmes aides réécrites d'un fichier
à l'autre : le balayage de `app/` (68 fichiers), la base de test (34), la
fabrique de compte (48 — avec un champ qui n'existe pas), des aides importées
depuis un AUTRE fichier de tests (11), la portée des scripts shell refaite à la
main. Chaque copie avait déjà divergé : seuils de cas zéro différents, portée
qui ne voyait pas les hooks git, `__pycache__` exclu ou non.

## Ce que ce fichier refuse

Chaque motif de `MOTIFS` ne s'écrit que dans son aide. Ailleurs, il est une
copie. Un motif balaie les `*.py` de son dossier : `api/tests/`, ou `scripts/ci/`
pour les outils de la CI, qui ont leur propre porte (#3287). Une exception se
DÉCLARE (`EXCEPTIONS`, avec sa raison) et le contrôle échoue si elle cesse de servir.
"""

from __future__ import annotations

import ast
import pathlib
import re
from collections import defaultdict
from dataclasses import dataclass

from tests.aides_empreintes import empreinte_normalisee, est_une_fixture, taille
from tests.conftest import racine_depot

TESTS = pathlib.Path(__file__).resolve().parent
SCRIPTS_CI = racine_depot() / "scripts" / "ci"
CE_FICHIER = pathlib.Path(__file__).name


@dataclass(frozen=True)
class Motif:
    nom: str
    regex: re.Pattern
    aide: str | None  #: le seul fichier où il s'écrit — None : nulle part
    remede: str
    dossier: pathlib.Path = TESTS  #: ce qu'il balaie : les `*.py` de ce dossier


#  `git ls-files` écrit à la main : un appel en liste (`'ls-files'`) ou en ligne
#  (`"git ls-files …"`). Les deux dossiers ont chacun leur porte (#3284, #3287).
_LS_FILES = re.compile(r"[\"'](?:git\s+)?ls-files\b")


MOTIFS = (
    Motif(
        "balayage de app/",
        #  `rglob` ou `glob`, motif nu ou à préfixe (`"contenus_legaux*.py"`) : vingt
        #  `.glob` d'un sous-dossier de `app/` échappaient à l'ancien motif, dont deux
        #  sans plancher (#3438). Les tests (`TESTS`) et les migrations (`VERSIONS`,
        #  `"tests/…"`) ne sont pas `app/` : ils ont leurs portes, `sources_api` et
        #  `aides_migrations`.
        re.compile(r"(?<!TESTS)(?<!VERSIONS)\.r?glob\(\s*[\"'](?!tests/)[^\"']*\*\.py[\"']\s*\)"),
        "aides_sources.py",
        "`aides_sources.modules_app(sous_dossier, motif=, recursif=)` — cas zéro et cache compris",
    ),
    Motif(
        "schéma de test posé à la main",
        re.compile(r"\bschema_jetable\(|CREATE SCHEMA"),
        "aides_base.py",
        "la fixture `session` (conftest), ou `aides_base.moteur_de_test()`",
    ),
    Motif(
        "fixture session qui refait la base de test",
        #  Une fixture `session` locale qui ne dépend pas de celle du conftest et
        #  rouvre `Session(moteur_de_test(…))` : la même base, écrite à côté (#1604).
        re.compile(
            r"def session\((?![^)]*\bsession\b)[^)]*\):(?:(?!\n\S)[\s\S])*?Session\(moteur_de_test\("
        ),
        "conftest.py",
        "`def session(session): …` — la locale AJOUTE ses données à celle du conftest",
    ),
    Motif(
        "champ inexistant d'Utilisateur",
        re.compile(r"\bmot_de_passe_hash\b"),
        None,
        "`aides_base.compte(session, …)` — le champ réel est `hashed_password`",
    ),
    Motif(
        "aide importée depuis un fichier de tests",
        re.compile(
            r"^\s*(?:from\s+(?:tests\.|\.)?test_\w+\s+import|import\s+tests\.test_\w+)",
            re.MULTILINE,
        ),
        None,
        "une aide partagée vit dans un `tests/aides_*.py`, jamais dans un test",
    ),
    Motif(
        "migration chargée à la main",
        re.compile(r"\bspec_from_file_location\("),
        "aides_migrations.py",
        "`aides_migrations.charger_migration(motif)`",
    ),
    Motif(
        "horloge dépréciée",
        re.compile(r"\butcnow\("),
        None,
        "`app.utils.horloge.maintenant()` — l'UTC naïf de la base",
    ),
    Motif(
        "docstrings écartées à la main",
        #  Quatre copies jusqu'au 07/10/2026 (#1725), dont une qui écartait aussi
        #  la première chaîne d'un `if` ou d'un `for`.
        re.compile(r"isinstance\(\s*corps\[0\]\.value,\s*ast\.Constant\s*\)"),
        "aides_sources.py",
        "`aides_sources.docstrings(arbre)` ou `aides_sources.chaines_du_code(arbre)`",
    ),
    Motif(
        "patrimoine vidé à la main",
        #  Le défaut du 24/10/2026 (#2223) : une fixture ne supprimait que les
        #  copropriétés, et SQLAlchemy déliait les bâtiments qu'un test précédent
        #  avait laissés — six erreurs, sur le lot d'un autre. Vider UNE table du
        #  patrimoine, c'est laisser les autres incohérentes.
        re.compile(
            r"select\((?:Copropriete|Batiment|Perimetre)\)\)\.all\(\)[^\n]*:\s*\n\s*\w+\.delete\("
            r"|\bdelete\((?:Copropriete|Batiment|Perimetre)\)"
            r"|purger_referentiellement\(\s*\w+,\s*(?:Copropriete|Batiment|Perimetre)\b"
            r"|(?i:delete\s+from\s+\"?(?:copropriete|batiment|perimetre)\b)"
        ),
        "aides_purge.py",
        "`aides_purge.vider_patrimoine(session)` — l'arbre seul : `vider_perimetres(session)`",
    ),
    Motif(
        "session de test jamais fermée",
        #  `session = Session(moteur_de_test())` garde sa connexion ouverte : le
        #  retrait du schéma du test l'attendait 10 s, puis échouait et laissait le
        #  schéma derrière lui (#2223, cinq tests sur la suite parallèle).
        re.compile(r"=\s*Session\(\s*moteur_de_test\("),
        None,
        "la fixture `session` (conftest), ou `with Session(moteur_de_test()) as s:`",
    ),
    Motif(
        "tables reposées sur la base du processus",
        #  Chaque fichier trouve la base du processus neuve, toutes les tables posées
        #  (`conftest._base_du_processus_neuve`, `aides_purge.remettre_a_neuf`) : 58
        #  `create_all(engine)` resondaient le catalogue à chaque test, pour 589
        #  fonctions de test (#3442).
        re.compile(r"\bcreate_all\(\s*engine\b"),
        None,
        "rien : la base du processus a déjà ses tables (`conftest._base_du_processus_neuve`)",
    ),
    Motif(
        "portée des scripts shell",
        re.compile(r"glob\(\s*[\"'][^\"']*\*\.sh[\"']"),
        "conftest.py",
        "`conftest.scripts_shell_versionnes()`",
    ),
    Motif(
        "portée des consignes lue sur le disque",
        #  Au poste, `.claude/worktrees/` porte les copies des autres sessions,
        #  `node_modules` compris : un parcours RÉCURSIF du disque les juge (#3241).
        #  Un `glob("*.md")` dans le dossier d'une skill n'y descend pas.
        #  Limite assumée : il lit l'écriture en ligne, pas une constante qui
        #  nommerait `.claude` plus haut — la règle est dans api-scaffold/TESTS.md.
        re.compile(
            r"[\"']\.claude[\"'](?:\s*/\s*[\"'][^\"']*[\"'])*\s*\)\s*"
            r"\.(?:rglob\(|glob\(\s*[\"'][^\"']*\*\*)"
        ),
        None,
        '`conftest.fichiers_versionnes(".claude/*.md", racine=racine)` — ce que git suit',
    ),
    Motif(
        "portée de git lue à la main",
        #  Un `git ls-files` écrit dans un test échappait au marqueur `balayage` :
        #  le rejeu au poste ne jouait pas `test_hotes_fictifs`, et un vrai domaine
        #  en commentaire a coûté un tour de CI de 20 min (#3284). Par la porte,
        #  le test est reconnu (`aides_balayages`).
        _LS_FILES,
        "conftest.py",
        "`conftest.fichiers_versionnes(*motifs, relatifs=True)` ; le mode suivi : "
        "`conftest.index_versionne(*motifs)`",
    ),
    Motif(
        "routes lues dans app.routes",
        #  Cette version de FastAPI n'aplatit plus les routes incluses : `app.routes`
        #  rend des `_IncludedRouter` opaques. Le garde « plus aucune route DELETE »
        #  y bouclait sans rencontrer un seul de ses chemins, et ne jugeait rien
        #  (#3437). Un `app.routes` entre accents graves est une mention, pas un appel.
        re.compile(r"(?<!`)\bapp\.routes\b(?!`)"),
        None,
        "`aides_sources.operations_montees(app)` — `(méthode, chemin, route)`, masquées comprises",
    ),
    Motif(
        "marque au hasard qui porte des chiffres",
        #  Une adresse d'essai, `resident-41290245@…`, contenait le « 902 » qu'un test
        #  exigeait absent de tout le document : `main` rougissait au hasard (#4206).
        re.compile(r"\.hex\[:"),
        "aides_hasard.py",
        "`aides_hasard.marque_unique(longueur)` — ni chiffre ni voyelle",
    ),
    Motif(
        "portée de git lue à la main dans scripts/ci",
        #  Quatre outils de la CI l'écrivaient chacun à sa façon : l'un levait, l'autre
        #  rendait INCONNU, les portées divergeaient (#3287). `api/tests` et
        #  `scripts/ci` ne partagent aucun module : chacun a sa porte.
        _LS_FILES,
        "scans_fichiers.py",
        "`scans_fichiers.fichiers_versionnes(globs, racine)` — `[]` : tout le dépôt",
        SCRIPTS_CI,
    ),
)

#: (motif, fichier) → pourquoi ce fichier a le droit d'écrire le motif.
EXCEPTIONS: dict[tuple[str, str], str] = {
    ("balayage de app/", "test_dependances_declarees.py"): (
        "son second `rglob` lit `alembic/`, que `aides_sources` ne couvre pas : "
        "une migration importe aussi des modules tiers"
    ),
    ("balayage de app/", "aides_migrations.py"): (
        "il est la porte des DEUX chaînes de migrations (`alembic/`, `alembic_plateforme/`), "
        "que `aides_sources` ne couvre pas (#3438)"
    ),
    ("schéma de test posé à la main", "test_schemas_jetables_perimes.py"): (
        "il pose des schémas sous des NOMS choisis — périmé, sans heure lisible — "
        "pour éprouver la purge (#2223) : `moteur_de_test` rend toujours un nom neuf"
    ),
    ("marque au hasard qui porte des chiffres", "test_schemas_jetables_perimes.py"): (
        "il forge des noms de schéma à la forme exacte que la purge reconnaît, "
        "hexadécimal compris ; ils ne paraissent dans aucun document"
    ),
    ("balayage de app/", "test_python_sans_avertissement_de_syntaxe.py"): (
        "il COMPILE chaque fichier de `app/`, `tests/`, `alembic/` et `scripts/` : "
        "`aides_sources` ne lit que `app/`, et ne compile rien"
    ),
    ("routes lues dans app.routes", "test_routeurs_montes.py"): (
        "il relève l'IDENTITÉ des routeurs atteints en descendant les `_IncludedRouter` "
        "lui-même, et ÉCHOUE si `original_router` disparaît : il est le témoin de la "
        "représentation que `operations_montees` suppose"
    ),
    ("portée de git lue à la main", "test_releve_scripts_complet.py"): (
        "il est le TÉMOIN de la porte : il confronte `scripts_shell_versionnes` à ce "
        "que git rend, lu à part — par la porte, il se comparerait à elle-même (#3284)"
    ),
}


def _fichiers(dossier: pathlib.Path = TESTS) -> list[pathlib.Path]:
    return sorted(p for p in dossier.glob("*.py") if p.name != CE_FICHIER)


def _ecarts(motif: Motif, fichiers) -> list[str]:
    ecarts = []
    for chemin, texte in fichiers:
        if chemin == motif.aide or (motif.nom, chemin) in EXCEPTIONS:
            continue
        n = len(motif.regex.findall(texte))
        if n:
            ecarts.append(f"{chemin} ({n})")
    return ecarts


def _textes(dossier: pathlib.Path = TESTS):
    return [(p.name, p.read_text(encoding="utf-8")) for p in _fichiers(dossier)]


def test_aucune_aide_n_est_recopiee():
    textes = {d: _textes(d) for d in {m.dossier for m in MOTIFS}}
    fautes = [
        f"• {m.nom} — {', '.join(e)}\n    → {m.remede}"
        for m in MOTIFS
        if (e := _ecarts(m, textes[m.dossier]))
    ]
    assert not fautes, "Aides de test recopiées hors de leur module :\n" + "\n".join(fautes)


def test_le_controle_voit_ses_motifs():
    """Cas zéro : chaque aide porte bien son propre motif, et la portée lit des fichiers."""
    textes = {d: dict(_textes(d)) for d in {m.dossier for m in MOTIFS}}
    assert len(textes[TESTS]) > 200, "la portée ne lit presque rien : le dossier des tests a bougé"
    assert len(textes[SCRIPTS_CI]) > 10, "la portée ne lit presque rien : scripts/ci a bougé"
    muets = [
        m.nom for m in MOTIFS if m.aide and not m.regex.search(textes[m.dossier].get(m.aide, ""))
    ]
    assert not muets, f"motif(s) qui ne reconnaissent plus leur propre aide : {muets}"


def test_le_controle_sait_REFUSER():
    forges = {
        "balayage de app/": 'for p in (_APP / "routers" / "flux").glob("*.py"):',
        "schéma de test posé à la main": "moteur, retirer = schema_jetable(url)",
        "fixture session qui refait la base de test": (
            "def session():\n    with Session(moteur_de_test()) as s:\n        yield s\n"
        ),
        "champ inexistant d'Utilisateur": 'Utilisateur(mot_de_passe_hash="x")',
        "aide importée depuis un fichier de tests": "from tests.test_autre import _aide",
        "migration chargée à la main": "spec = importlib.util.spec_from_file_location(n, c)",
        "horloge dépréciée": "t = datetime.utcnow()",
        "docstrings écartées à la main": "if isinstance(corps[0].value, ast.Constant):",
        "patrimoine vidé à la main": (
            "for ligne in session.exec(select(Copropriete)).all():\n    session.delete(ligne)\n"
        ),
        "session de test jamais fermée": "session = Session(moteur_de_test())",
        "tables reposées sur la base du processus": "SQLModel.metadata.create_all(engine)",
        "portée des scripts shell": 'racine.rglob("*.sh")',
        "portée des consignes lue sur le disque": '(_RACINE / ".claude" / "skills").rglob("*.md")',
        "portée de git lue à la main": 'subprocess.run(["git", "ls-files", "-z"], cwd=RACINE)',
        "routes lues dans app.routes": "for route in app.routes:",
        "marque au hasard qui porte des chiffres": 'f"T-{uuid.uuid4().hex[:6]}"',
        "portée de git lue à la main dans scripts/ci": (
            "subprocess.run(['git', '-C', racine, 'ls-files', '-z', '--', '*.sh'], check=True)"
        ),
    }
    assert set(forges) == {m.nom for m in MOTIFS}, "un motif n'a pas son extrait forgé"
    muets = [m.nom for m in MOTIFS if not _ecarts(m, [("test_forge.py", forges[m.nom])])]
    assert not muets, f"motif(s) qui laissent passer leur copie : {muets}"


def test_chaque_exception_sert_encore():
    par_nom = {m.nom: m for m in MOTIFS}
    mortes = [
        f"{nom} / {fichier}"
        for (nom, fichier) in EXCEPTIONS
        if not par_nom[nom].regex.search(dict(_textes(par_nom[nom].dossier)).get(fichier, ""))
    ]
    assert not mortes, f"exception(s) qui ne servent plus — à retirer : {mortes}"


# ── Les copies que les motifs ne nomment pas : l'empreinte du corps (#2950) ─────
#
#  `MOTIFS` refuse onze copies CONNUES. L'audit du 23/11/2026 en a trouvé dix
#  autres par empreinte d'arbre syntaxique — la fixture `cs` d'`aides_fil`
#  recopiée deux fois, `_config`, `_schema`, `_classeur`… : des fonctions au corps
#  identique dans deux fichiers, qu'aucun motif textuel ne pouvait prévoir. Une
#  fonction de niveau module (une fixture comprise) se compare donc par son
#  empreinte : signature, décorateurs et corps, docstring retirée.

#: En dessous, un corps est trop court pour être une notion (`return None`,
#: `yield session`) : deux fichiers ont le droit d'écrire la même ligne. Une fixture
#: ou une classe en a assez de deux : `with base_http() as m: yield m`, recopiée dans
#: cinquante-huit fichiers, n'en comptait que deux (#3440).
INSTRUCTIONS_MINIMUM = 3
INSTRUCTIONS_MINIMUM_FIXTURE = 2

#: Groupes au corps identique que l'on garde, avec leur raison. 🔴 Liste qui ne
#: fait que BAISSER : une entrée dont le groupe a disparu fait échouer.
COPIES_ADMISES: dict[frozenset[str], str] = {}


def empreintes(source: str) -> dict[str, tuple[str, str]]:
    """{empreinte: (nom, ligne)} des fonctions et classes de niveau module assez longues.

    Noms locaux renommés et décorateurs ramenés à leur forme (`aides_empreintes`) :
    deux copies qui ne diffèrent que par `as m` / `as moteur`, ou par le nom de la
    classe, ont la même empreinte (#3440, #3441). PURE."""
    trouvees = {}
    for noeud in ast.parse(source).body:
        if not isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        court = isinstance(noeud, ast.ClassDef) or est_une_fixture(noeud)
        if taille(noeud) < (INSTRUCTIONS_MINIMUM_FIXTURE if court else INSTRUCTIONS_MINIMUM):
            continue
        trouvees[empreinte_normalisee(noeud)] = (noeud.name, str(noeud.lineno))
    return trouvees


def copies_entre_fichiers(textes) -> list[frozenset[str]]:
    """Les groupes `{fichier:fonction}` au corps identique, dans deux fichiers au moins. PURE."""
    par_empreinte: dict[str, set[str]] = defaultdict(set)
    for fichier, texte in textes:
        for empreinte, (nom, _ligne) in empreintes(texte).items():
            par_empreinte[empreinte].add(f"{fichier}:{nom}")
    return [
        frozenset(groupe)
        for groupe in par_empreinte.values()
        if len({membre.split(":")[0] for membre in groupe}) > 1
    ]


def test_aucune_fonction_recopiee_d_un_fichier_de_tests_a_l_autre():
    groupes = copies_entre_fichiers(_textes() + [(CE_FICHIER, pathlib.Path(__file__).read_text())])
    neufs = sorted(sorted(g) for g in groupes if g not in COPIES_ADMISES)
    assert not neufs, (
        "Fonction(s) au corps identique dans plusieurs fichiers de tests — la remonter "
        "dans un `tests/aides_*.py` et l'importer (une fixture s'importe par son nom) :\n"
        + "\n".join(f"  • {', '.join(g)}" for g in neufs)
    )
    mortes = sorted(sorted(g) for g in COPIES_ADMISES if g not in groupes)
    assert not mortes, f"copie(s) admise(s) qui n'existent plus — à retirer : {mortes}"


def test_l_empreinte_sait_REFUSER():
    fixture = (
        "@pytest.fixture()\ndef cs():\n    '''{doc}'''\n    a = 1\n    b = a + 1\n    yield b\n"
    )
    groupes = copies_entre_fichiers(
        [
            ("test_a.py", fixture.format(doc="Un membre du conseil.")),
            ("test_b.py", fixture.format(doc="Une autre docstring : même corps.")),
            ("test_c.py", "def f():\n    return None\n"),
            ("test_d.py", "def g():\n    return None\n"),
        ]
    )
    assert groupes == [frozenset({"test_a.py:cs", "test_b.py:cs"})], groupes


def test_l_empreinte_voit_les_copies_RENOMMEES():
    """Une fixture de deux instructions sous deux décorateurs et deux noms locaux, une
    classe sous deux noms : des copies (#3440, #3441). Les fixtures DEMANDÉES par une
    fixture (ses paramètres) la distinguent : pytest les injecte par leur nom."""
    groupes = copies_entre_fichiers(
        [
            (
                "test_a.py",
                "@pytest.fixture()\ndef moteur():\n    with b() as m:\n        yield m\n",
            ),
            (
                "test_b.py",
                "@pytest.fixture\ndef moteur_x():\n    with b() as mo:\n        yield mo\n",
            ),
            (
                "test_c.py",
                "@pytest.fixture\ndef moteur(lots):\n    with b() as m:\n        yield m\n",
            ),
            (
                "test_d.py",
                "@pytest.fixture\ndef moteur(disque):\n    with b() as m:\n        yield m\n",
            ),
            ("test_e.py", "class _R:\n    def __init__(self, c):\n        self.c = c\n"),
            ("test_f.py", "class _Rep:\n    def __init__(self, code):\n        self.c = code\n"),
        ]
    )
    assert sorted(sorted(g) for g in groupes) == [
        ["test_a.py:moteur", "test_b.py:moteur_x"],
        ["test_e.py:_R", "test_f.py:_Rep"],
    ], groupes

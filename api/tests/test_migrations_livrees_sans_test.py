"""Un test qui rejoue une migration LIVRÉE se retire (#3439, décision du 30/09/2026).

Une migration de données s'éprouve dans son lot. Une fois en production, elle ne se
rejoue plus : son test fige de l'historique, et casse à la première retouche du seed
sans rien protéger. Le 13/12/2026, treize migrations livrées depuis des semaines
(la 0298 depuis la v2.180.0) gardaient encore le leur.

La règle : un appel de `charger_migration` / `chemin_migration` qui désigne une
migration portée par l'AVANT-DERNIÈRE étiquette `v*` est refusé. Pas la dernière :
le test d'un lot existe forcément au moment où la MEP pose l'étiquette, et la suite
rougirait aussitôt, sur `main` et sur toutes les PR, sans qu'aucun commit le puisse
éviter. Le train suivant le retire, dans un lot ordinaire.

Ce retrait se juge AVANT de publier (#3983) : la dernière étiquette devient l'avant-dernière
dès que le train pose la sienne. Le point 0i du pré-check joue donc la même règle au rang 0
(`verdict_precheck`, par `scripts/poste/verifier_tests_migrations.py`). Le 23/12/2026, le
test de la 0403, livrée en v4.29.0, était vert au rejeu et sur la PR ; `main` a rougi à la
publication de la v4.30.0. Et le post-check la joue sur `origin/main` (`verdict_post_mep`),
dès la mise en ligne : le train n° 31 s'est encore arrêté au dernier moment sur le test de la
0412 (25/12/2026, #4064).

Fermé par défaut : un argument que l'AST ne résout pas en numéro, ou un dossier hors
des deux chaînes, se déclare dans `EXCEPTIONS` avec sa raison ; une exception qui ne
sert plus fait échouer. Les gardes génériques (`test_migration_de_tete.py`,
`test_migrations.py`, `test_textes_livres.py`…) restent : ils couvrent la prochaine.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys

from tests.aides_migrations import RACINE_DEPOT, migrations_livrees
from tests.aides_sources import sources_api

SCRIPT = "scripts/poste/verifier_tests_migrations.py"
FONCTIONS = frozenset({"charger_migration", "chemin_migration"})

#: (fichier, appel tel qu'`ast.unparse` l'écrit) → pourquoi il n'est pas jugé.
EXCEPTIONS: dict[tuple[str, str], str] = {
    ("test_migration_de_tete.py", "aides_migrations.charger_migration(revision)"): (
        "la tête du graphe, lue à l'exécution : la garde générique de la prochaine migration"
    ),
    ("test_migration_de_tete.py", "aides_migrations.chemin_migration(tete)"): (
        "le cas zéro du même test : la tête trouvée a son fichier"
    ),
    ("test_email_templates.py", "charger_migration(chemin.name)"): (
        "toutes les migrations qui touchent `modele_email`, balayées : une garde générique"
    ),
    ("test_verifier_heif.py", "charger_migration('verifier_heif', API / 'scripts')"): (
        "un script de l'image chargé par la même aide, pas une migration"
    ),
}


def _chaine(dossier: ast.expr | None) -> str | None:
    """La chaîne que désigne le second argument : aucun → celle d'une copropriété."""
    if dossier is None:
        return "copropriete"
    texte = ast.unparse(dossier)
    if texte.endswith("VERSIONS_PLATEFORME"):
        return "plateforme"
    if texte.endswith("VERSIONS"):
        return "copropriete"
    return None


def chargements(source: str) -> list[tuple[str, str | None, str | None]]:
    """(appel, chaîne, numéro) de chaque chargement de migration du module ; la chaîne
    ou le numéro valent `None` quand l'AST ne les résout pas."""
    trouves = []
    for noeud in ast.walk(ast.parse(source)):
        if not isinstance(noeud, ast.Call):
            continue
        f = noeud.func
        nom = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
        if nom not in FONCTIONS or not noeud.args:
            continue
        motif = noeud.args[0]
        dossier = noeud.args[1] if len(noeud.args) > 1 else None
        dossier = next((k.value for k in noeud.keywords if k.arg == "dossier"), dossier)
        numero = None
        if isinstance(motif, ast.Constant) and isinstance(motif.value, str):
            trouve = re.match(r"\d{4}", motif.value)
            numero = trouve.group() if trouve else None
        trouves.append((ast.unparse(noeud), _chaine(dossier), numero))
    return trouves


def ecarts(sources, livrees, exceptions) -> tuple[list[str], set]:
    """Les chargements refusés, et les exceptions qui ont servi."""
    refuses, servies = [], set()
    for nom, source in sources:
        for appel, chaine, numero in chargements(source):
            if (nom, appel) in exceptions:
                servies.add((nom, appel))
            elif chaine is None or numero is None:
                refuses.append(f"{nom} : `{appel}` — chaîne ou numéro non résolus")
            elif (chaine, numero) in livrees:
                refuses.append(f"{nom} : `{appel}` — {chaine} {numero}, déjà livrée")
    return refuses, servies


def juger(livrees: frozenset[tuple[str, str]]) -> tuple[list[str], set]:
    """Les tests du dépôt qui rejouent une de ces migrations, et les exceptions qui ont
    servi. L'avant-dernière étiquette : la suite ; la dernière : le pré-check ;
    `origin/main` : le post-check."""
    sources = [
        (chemin.name, texte)
        for chemin, texte in sources_api("tests", minimum=400)
        if chemin.name not in ("aides_migrations.py", "test_migrations_livrees_sans_test.py")
    ]
    return ecarts(sources, livrees, EXCEPTIONS)


def verdict_precheck(etiquette: str, version_main: str, refuses: list[str]) -> str:
    """`VERDICT|détail` du point 0i. PURE.

    L'étiquette doit être celle de la version de `main` : en retard d'une version, elle
    tairait les migrations que la dernière a livrées — INCONNU, jamais OK."""
    if not version_main or etiquette != f"v{version_main}":
        return (
            f"INCONNU|dernière étiquette {etiquette or '?'}, main en {version_main or '?'} : "
            "`git fetch --tags`, ou attendre que l'étiquette soit posée"
        )
    if refuses:
        return (
            f"FAIL|{len(refuses)} test(s) à retirer avant de publier, main rougirait après "
            f"({etiquette}) : " + " ; ".join(refuses)
        )
    return f"OK|aucun test ne rejoue une migration que {etiquette} a livrée"


def verdict_post_mep(refuses: list[str]) -> str:
    """`VERDICT|détail` du point 0i au post-check. PURE.

    ÉCART, jamais FAIL : la mise en ligne est bonne, et le test de ce train est encore là
    par construction. Le détail nomme ce que le train suivant doit retirer."""
    if refuses:
        return f"ECART|{len(refuses)} test(s) à retirer avant le prochain train : " + " ; ".join(
            refuses
        )
    return "OK|aucun test ne rejoue une migration en ligne"


def test_aucun_test_ne_rejoue_une_migration_livree():
    etiquette, livrees = migrations_livrees(rang=1)
    refuses, servies = juger(livrees)
    assert not refuses, (
        f"Ces tests rejouent une migration que l'étiquette {etiquette} a déjà livrée : "
        "elle ne se rejoue plus en production, retirer le test (#3439).\n" + "\n".join(refuses)
    )
    assert not set(EXCEPTIONS) - servies, (
        f"Exceptions qui ne servent plus : {sorted(set(EXCEPTIONS) - servies)}"
    )


def test_le_controle_voit_les_trois_refus():
    """Témoin, sans git : livrée, non résolue, hors chaîne — et ce qui passe."""
    source = (
        "from tests import aides_migrations\n"
        "from tests.aides_migrations import VERSIONS_PLATEFORME, charger_migration\n"
        "_a = aides_migrations.charger_migration('0298')\n"
        "_b = charger_migration('0006', VERSIONS_PLATEFORME)\n"
        "_c = charger_migration(nom)\n"
        "_d = charger_migration('outil', AILLEURS)\n"
        "_e = charger_migration('0361_neuve.py')\n"
        "_f = charger_migration('0006')\n"
    )
    livrees = frozenset({("copropriete", "0298"), ("plateforme", "0006")})
    refuses, _ = ecarts([("test_x.py", source)], livrees, {})
    assert [r.split("`")[1] for r in refuses] == [
        "aides_migrations.charger_migration('0298')",
        "charger_migration('0006', VERSIONS_PLATEFORME)",
        "charger_migration(nom)",
        "charger_migration('outil', AILLEURS)",
    ]
    _, servies = ecarts([("test_x.py", source)], livrees, {("test_x.py", "charger_migration(nom)")})
    assert servies == {("test_x.py", "charger_migration(nom)")}


def test_le_precheck_refuse_avant_la_publication():
    """Le cas du 23/12/2026, sans git : la 0403 livrée par la dernière étiquette (#3983)."""
    livrees = frozenset({("copropriete", "0403")})
    livre = ("test_politique.py", "_m = charger_migration('0403')\n")
    du_lot = ("test_neuf.py", "_m = charger_migration('0405')\n")
    refuses, _ = ecarts([livre, du_lot], livrees, {})
    rendu = verdict_precheck("v4.29.0", "4.29.0", refuses)
    assert rendu.startswith("FAIL|1 test") and "test_politique.py" in rendu
    assert "test_neuf.py" not in rendu, "la migration du lot n'est pas encore livrée"
    assert verdict_precheck("v4.29.0", "4.29.0", []).startswith("OK|")
    #  Étiquette en retard sur main, ou version illisible : rien n'est mesuré.
    assert verdict_precheck("v4.28.0", "4.29.0", []).startswith("INCONNU|")
    assert verdict_precheck("v4.29.0", "", []).startswith("INCONNU|")


def test_le_post_check_signale_sans_echouer():
    """Le cas du train n° 31, sans git : la 0412 vient d'être mise en ligne (#4064)."""
    refuses, _ = ecarts(
        [("test_politique.py", "_m = charger_migration('0412')\n")],
        frozenset({("copropriete", "0412")}),
        {},
    )
    rendu = verdict_post_mep(refuses)
    assert rendu.startswith("ECART|1 test") and "test_politique.py" in rendu
    assert verdict_post_mep([]).startswith("OK|")


def _verdict_du_script(*args: str) -> str:
    return subprocess.run(
        [sys.executable, str(RACINE_DEPOT / SCRIPT), *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_le_post_check_joue_cette_regle_sur_ce_qui_est_en_ligne():
    """Sur une révision lisible, un verdict ; sur une qui ne l'est pas, INCONNU."""
    assert re.match(r"(OK|ECART)\|", _verdict_du_script("--en-ligne", "HEAD"))
    assert _verdict_du_script("--en-ligne", "revision-absente").startswith("INCONNU|")
    post = (RACINE_DEPOT / "scripts/lib/lib-precheck-post.sh").read_text(encoding="utf-8")
    assert f"{SCRIPT} --en-ligne origin/main" in post


def test_le_precheck_joue_cette_regle_au_rang_0():
    """Le script du point 0i rend un verdict lisible, et le pré-check le lance."""
    rendu = _verdict_du_script("--version-main", "0.0.0")
    assert re.match(r"INCONNU\|dernière étiquette v\d", rendu), rendu
    lot = (RACINE_DEPOT / "scripts/lib/lib-precheck-lot.sh").read_text(encoding="utf-8")
    assert SCRIPT in lot

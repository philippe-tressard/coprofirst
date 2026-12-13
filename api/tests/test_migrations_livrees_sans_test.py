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

Fermé par défaut : un argument que l'AST ne résout pas en numéro, ou un dossier hors
des deux chaînes, se déclare dans `EXCEPTIONS` avec sa raison ; une exception qui ne
sert plus fait échouer. Les gardes génériques (`test_migration_de_tete.py`,
`test_migrations.py`, `test_textes_livres.py`…) restent : ils couvrent la prochaine.
"""

from __future__ import annotations

import ast
import re

from tests.aides_migrations import migrations_livrees
from tests.aides_sources import sources_api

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


def test_aucun_test_ne_rejoue_une_migration_livree():
    etiquette, livrees = migrations_livrees(rang=1)
    sources = [
        (chemin.name, texte)
        for chemin, texte in sources_api("tests", minimum=400)
        if chemin.name not in ("aides_migrations.py", "test_migrations_livrees_sans_test.py")
    ]
    refuses, servies = ecarts(sources, livrees, EXCEPTIONS)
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

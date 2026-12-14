"""Les aides des autotests de `scripts/` s'écrivent une fois (audit du 13/12/2026, #3468).

La même ligne « PASS … FAIL » était recopiée dans 35 scripts, sous deux conventions
d'arguments (« attendu puis obtenu », et l'inverse) : un « attendu » affiché pouvait
être l'obtenu. `scripts/lib/lib-autotest.sh` porte `autotest_egal`, un ordre.

Les autotests s'y rangent au fil de l'eau. Ce contrôle tient :

- aucune NOUVELLE définition d'une ligne d'aide « PASS … FAIL » hors de la lib ;
- les existantes sont figées par fichier, et le plafond ne fait que baisser : un
  fichier qui en a moins que son plafond doit voir son plafond abaissé ;
- le cas zéro : la lib définit `autotest_egal`, et le relevé lit bien les scripts ;
- côté Python, `attendre()` et le `git()` d'un dépôt jetable ne se définissent que dans
  `scripts/ci/aides_autotest.py` (ils étaient recopiés dans quatre et trois scripts).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from tests.conftest import fichiers_versionnes, scripts_shell_versionnes

RACINE = Path(__file__).resolve().parents[2]
LIB = "scripts/lib/lib-autotest.sh"

#: Une aide d'une ligne : `nom() { … PASS … FAIL … }`.
AIDE = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_]*\(\)\s*\{.*\bPASS\b.*\bFAIL\b")

#: Les aides encore recopiées le 14/12/2026, par fichier. Ne peut que baisser.
FIGEES = {
    "deploiement/standard/correctifs-systeme.sh": 2,
    "scripts/ci/apt-ci.sh": 1,
    "scripts/ci/mesure-postgresql.sh": 1,
    "scripts/ci/veille-securite.sh": 1,
    "scripts/exploitation/banc-volumes.sh": 1,
    "scripts/exploitation/restaurer-copie-hors-site.sh": 1,
    "scripts/lib/lib-apt.sh": 1,
    "scripts/lib/lib-audit-acces.sh": 1,
    "scripts/lib/lib-audit-arbre.sh": 1,
    "scripts/lib/lib-audit-comptes.sh": 1,
    "scripts/lib/lib-audit-conteneurs.sh": 1,
    "scripts/lib/lib-audit-persistance.sh": 1,
    "scripts/lib/lib-audit-securite.sh": 1,
    "scripts/lib/lib-constats.sh": 1,
    "scripts/lib/lib-env-base.sh": 1,
    "scripts/lib/lib-failover.sh": 1,
    "scripts/lib/lib-fichiers-parasites.sh": 1,
    "scripts/lib/lib-jeton-tunnel-clair.sh": 2,
    "scripts/lib/lib-journal-acces.sh": 1,
    "scripts/lib/lib-maj-paquets.sh": 1,
    "scripts/lib/lib-mises-a-jour.sh": 1,
    "scripts/lib/lib-notification.sh": 1,
    "scripts/lib/lib-paquets-proscrits.sh": 1,
    "scripts/lib/lib-paquets.sh": 1,
    "scripts/lib/lib-ports-ecoute.sh": 1,
    "scripts/lib/lib-replication.sh": 1,
    "scripts/lib/lib-ssh-mot-de-passe.sh": 1,
    "scripts/lib/lib-ssh-noeuds.sh": 1,
}

#: Le relevé lit 160 scripts le 14/12/2026 : sous 120, il ne lit plus le dépôt.
PLANCHER_SCRIPTS = 120


def aides_par_fichier(textes: dict[str, str]) -> dict[str, int]:
    """Le nombre d'aides d'une ligne de chaque texte, la lib exceptée."""
    comptes = {}
    for chemin, texte in textes.items():
        if chemin == LIB:
            continue
        n = sum(1 for ligne in texte.splitlines() if AIDE.match(ligne))
        if n:
            comptes[chemin] = n
    return comptes


def ecarts(comptes: dict[str, int], figees: dict[str, int]) -> list[str]:
    """Les aides neuves, et les plafonds à abaisser."""
    sortie = []
    for chemin, n in sorted(comptes.items()):
        plafond = figees.get(chemin, 0)
        if n > plafond:
            sortie.append(
                f"{chemin} : {n} aide(s) « PASS … FAIL » pour {plafond} admise(s) — "
                f"sourcer {LIB} et appeler autotest_egal"
            )
    for chemin, plafond in sorted(figees.items()):
        n = comptes.get(chemin, 0)
        if n < plafond:
            sortie.append(f"{chemin} : {n} aide(s), plafond {plafond} — abaisser FIGEES")
    return sortie


def _textes() -> dict[str, str]:
    return {
        str(p.relative_to(RACINE)): p.read_text(encoding="utf-8", errors="replace")
        for p in scripts_shell_versionnes()
    }


def test_aucune_aide_d_autotest_recopiee_hors_de_la_lib():
    textes = _textes()
    assert len(textes) >= PLANCHER_SCRIPTS, (
        f"{len(textes)} scripts lus : le relevé ne lit plus le dépôt"
    )
    trouves = ecarts(aides_par_fichier(textes), FIGEES)
    assert not trouves, "Aide d'autotest shell recopiée (#3468) :\n" + "\n".join(
        f"  • {e}" for e in trouves
    )


def test_la_lib_porte_l_aide():
    texte = (RACINE / LIB).read_text(encoding="utf-8")
    assert re.search(r"^autotest_egal\(\)\s*\{", texte, re.MULTILINE), (
        f"{LIB} ne définit plus autotest_egal"
    )


def test_le_controle_refuse_une_copie_et_un_plafond_trop_haut():
    copie = 't() { [ "$2" = "$3" ] && echo "PASS  $1" || echo "FAIL  $1"; }'
    attendu = f"scripts/x.sh : 1 aide(s) « PASS … FAIL » pour 0 admise(s) — sourcer {LIB} et appeler autotest_egal"
    assert ecarts(aides_par_fichier({"scripts/x.sh": copie}), {}) == [attendu]
    assert ecarts(aides_par_fichier({LIB: copie}), {}) == []
    assert ecarts({}, {"scripts/x.sh": 1}) == [
        "scripts/x.sh : 0 aide(s), plafond 1 — abaisser FIGEES"
    ]
    relais = 't() { autotest_egal "$1" "$3" "$2" || st=1; }'
    assert aides_par_fichier({"scripts/x.sh": relais}) == {}


# ── Python : `attendre()` et `git()` ─────────────────────────────────────────

MODULE_PY = "scripts/ci/aides_autotest.py"

#: Une définition d'aide d'autotest Python, à toute profondeur.
AIDE_PY = re.compile(r"^\s*def (attendre|git)\(", re.MULTILINE)


def copies_python(textes: dict[str, str]) -> list[str]:
    """Les définitions de `attendre()` ou `git()` hors du module partagé."""
    return [
        f"{chemin} : def {m.group(1)}() — importer {MODULE_PY}"
        for chemin, texte in sorted(textes.items())
        if chemin != MODULE_PY
        for m in AIDE_PY.finditer(texte)
    ]


def test_aucune_aide_python_recopiee():
    textes = {
        str(p.relative_to(RACINE)): p.read_text(encoding="utf-8", errors="replace")
        for p in fichiers_versionnes("scripts/*.py")
    }
    assert MODULE_PY in textes, f"{MODULE_PY} n'est plus lu : le relevé ne voit plus scripts/"
    trouves = copies_python(textes)
    assert not trouves, "Aide d'autotest Python recopiée (#3468) :\n" + "\n".join(
        f"  • {e}" for e in trouves
    )


def test_le_controle_python_refuse_une_copie():
    copie = "def _selftest():\n    def attendre(libelle, obtenu, voulu):\n        pass\n"
    assert copies_python({"scripts/ci/x.py": copie, MODULE_PY: copie}) == [
        f"scripts/ci/x.py : def attendre() — importer {MODULE_PY}"
    ]


def test_attendre_note_un_ecart():
    """Un `attendre` qui ne noterait rien rendrait vert tout autotest qui l'emploie."""
    programme = (
        "import sys; sys.path.insert(0, sys.argv[1]); from aides_autotest import attentes; "
        "e, a = attentes(); a('égal', 1, 1); a('différent', 1, 2); print(e)"
    )
    dossier = str((RACINE / MODULE_PY).parent)
    sortie = subprocess.run(
        [sys.executable, "-I", "-c", programme, dossier], capture_output=True, text=True, check=True
    ).stdout
    assert sortie.strip() == "['différent : obtenu 1, voulu 2']"

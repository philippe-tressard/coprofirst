"""La ligne datée des scripts d'exploitation s'écrit une fois : `lib-journal.sh` (#3465).

`log()` était recopiée au caractère près dans sept scripts, dont quatre CRÉÉS après sa
source (02/10/2026), et `MaJ-Hostachy.sh` datait tout son journal de sa première seconde.
Ce contrôle refuse une nouvelle définition de `log()` sous `scripts/`, hors de la lib et
des exceptions déclarées ci-dessous, chacune avec sa raison. Une exception qui ne sert plus
échoue aussi.

Les replis de `lib-alert`, `lib-notification` et `lib-rapport` (`if ! declare -f log`)
prennent le `log` de l'appelant quand il en a un : ils sont déclarés, comme les substituts
d'autotest.
"""

from __future__ import annotations

import re

from tests.conftest import racine_depot, scripts_shell_versionnes

LIB = "scripts/lib/lib-journal.sh"

#: Une définition de `log()` en tête de ligne.
DEFINITION = re.compile(r"^\s*log\(\)\s*\{")

#: Les définitions admises hors de la lib, par fichier, avec leur raison.
EXCEPTIONS = {
    "scripts/installation/durcir-noeud.sh": (
        "installation lancée à la main, sortie au terminal : une ligne sans date (printf)"
    ),
    "scripts/installation/durcir-sudoers.sh": (
        "installation lancée à la main, sortie au terminal : une ligne sans date (printf)"
    ),
    "scripts/lib/lib-images-base.sh": (
        "substitut d'autotest, dans le script d'essai écrit par le --selftest"
    ),
    "scripts/exploitation/auto-deploy.sh": "substitut muet de l'autotest (`log() { :; }`)",
    "scripts/lib/lib-health-watch.sh": "substitut d'autotest, sans date",
    "scripts/lib/lib-servir.sh": "substitut d'autotest qui trace les appels",
    "scripts/lib/lib-alert.sh": "repli quand l'appelant n'a pas de log (`declare -f log`)",
    "scripts/lib/lib-notification.sh": "repli quand l'appelant n'a pas de log (`declare -f log`)",
    "scripts/lib/lib-rapport.sh": "repli quand l'appelant n'a pas de log (`declare -f log`)",
}

#: Le relevé lit plus de 150 scripts le 14/12/2026 : sous 120, il ne lit plus le dépôt.
PLANCHER_SCRIPTS = 120


def definitions(textes: dict[str, str]) -> set[str]:
    """Les fichiers qui définissent `log()` en tête de ligne, la lib exceptée."""
    return {
        chemin
        for chemin, texte in textes.items()
        if chemin != LIB and any(DEFINITION.match(ligne) for ligne in texte.splitlines())
    }


def ecarts(trouves: set[str], exceptions: dict[str, str]) -> list[str]:
    """Les définitions neuves, et les exceptions qui ne servent plus."""
    neuves = [f"{f} : définit log() — sourcer {LIB}" for f in sorted(trouves - exceptions.keys())]
    mortes = [
        f"{f} : exception déclarée qui ne sert plus — la retirer"
        for f in sorted(exceptions.keys() - trouves)
    ]
    return neuves + mortes


def _textes() -> dict[str, str]:
    racine = racine_depot()
    return {
        str(p.relative_to(racine)): p.read_text(encoding="utf-8", errors="replace")
        for p in scripts_shell_versionnes()
        if str(p.relative_to(racine)).startswith("scripts/")
    }


def test_log_ne_se_definit_que_dans_lib_journal():
    textes = _textes()
    assert len(textes) >= PLANCHER_SCRIPTS, (
        f"{len(textes)} scripts lus : le relevé ne lit plus le dépôt"
    )
    assert any(DEFINITION.match(ligne) for ligne in textes[LIB].splitlines()), (
        "la lib ne définit plus log()"
    )
    probleme = ecarts(definitions(textes), EXCEPTIONS)
    assert not probleme, "Journal recopié (#3465) :\n" + "\n".join(probleme)


def test_le_releve_voit_une_copie_et_une_exception_morte():
    """Le cas fautif, prouvé : une copie neuve et une exception qui ne sert plus sont refusées."""
    textes = {
        LIB: 'log() { echo "[x] $*"; }\n',
        "scripts/exploitation/neuf.sh": 'log() { echo "[$(date)] $*"; }\n',
        "scripts/lib/lib-alert.sh": 'declare -f log >/dev/null || log() { echo "$*"; }\n',
    }
    assert ecarts(definitions(textes), {"scripts/ancien.sh": "raison"}) == [
        "scripts/exploitation/neuf.sh : définit log() — sourcer scripts/lib/lib-journal.sh",
        "scripts/ancien.sh : exception déclarée qui ne sert plus — la retirer",
    ]

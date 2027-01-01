"""Un `exec` sans commande ne fait pas taire la suite d'un script (#4473).

Ses redirections s'appliquent au shell lui-même : `exec 9>"$LOCK_FILE" 2>/dev/null`
ouvre le verrou, et envoie aussi l'erreur standard de TOUT le reste du script vers
`/dev/null`. `health-watch.sh` prenait ainsi son verrou : une commande introuvable, un
`rm` refusé ou une erreur de Python après lui n'atteignait jamais son journal.
Forme attendue : `{ exec 9>"$LOCK_FILE"; } 2>/dev/null`, où le silence s'arrête au `}`.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from tests.conftest import fichiers_versionnes

RACINE = Path(__file__).resolve().parents[2]
HEALTH_WATCH = RACINE / "scripts" / "exploitation" / "health-watch.sh"

#: Un mot : des guillemets, une expansion ou des caractères nus, accolés.
_MOT = r"""(?:"[^"]*"|'[^']*'|\$\{[^}]*\}|\$\([^)]*\)|[^\s;&|(){}"'])+"""
_REDIRECTION = rf"(?:\d*|\{{\w+\}}|&)(?:>>|>\||<>|[<>])&?[ \t]*{_MOT}"
#: `exec` en position de commande (branche de `case` comprise), suivi de redirections et de
#: rien d'autre.
_EXEC_SANS_COMMANDE = re.compile(
    r"(?:^|[;&|({!)]|\b(?:if|then|else|elif|do|while|until)\b)[ \t]*exec"
    rf"(?P<redirections>(?:[ \t]+{_REDIRECTION})+)[ \t]*(?=$|[;&|)}}#])"
)
_NULL = r"""["']?/dev/null["']?"""
#: L'erreur standard part vers /dev/null, directement ou en suivant la sortie standard.
_ERREUR_TUE = re.compile(rf"(?:2|&)>>?[ \t]*{_NULL}|{_NULL}[ \t]+2>&1")


def _lignes_logiques(texte: str):
    """(numéro de la première, texte) : une ligne coupée par `\\` se lit d'un tenant."""
    debut, tenue = 0, ""
    for n, ligne in enumerate(texte.splitlines(), 1):
        debut, tenue = (debut if tenue else n), tenue + ligne
        if tenue.endswith("\\") and not tenue.lstrip().startswith("#"):
            tenue = tenue[:-1] + " "
            continue
        yield debut, tenue
        tenue = ""
    if tenue:
        yield debut, tenue


def execs_qui_font_taire(texte: str) -> list[int]:
    return [
        n
        for n, ligne in _lignes_logiques(texte)
        if not ligne.lstrip().startswith("#")
        for m in _EXEC_SANS_COMMANDE.finditer(ligne)
        if _ERREUR_TUE.search(m["redirections"])
    ]


@pytest.mark.parametrize(
    "ligne",
    [
        'exec 9>"$LOCK_FILE" 2>/dev/null',
        'if ! exec 9>"$LOCK_FILE" 2>/dev/null; then',
        '    exec 9>"$L" 2>/dev/null || { log "abandon"; exit 0; }',
        "exec 2>/dev/null",
        "exec 2> /dev/null 9>x",
        "exec {fd}>x 2>>/dev/null",
        "exec >/dev/null 2>&1",
        "exec &>/dev/null",
        "[ -f x ] && exec 9<x 2>/dev/null",
        "a) exec 9>x 2>/dev/null ;;",
        "exec 9>${L} 2>/dev/null",
        'exec 9>"$D"/${L}.lock 2>/dev/null',
        'exec 9>x 2>"/dev/null"',
        "exec 9>x \\\n  2>/dev/null",
    ],
)
def test_les_formes_qui_font_taire_sont_vues(ligne):
    assert execs_qui_font_taire(f"echo ok\n{ligne}\n") == [2]


@pytest.mark.parametrize(
    "ligne",
    [
        '{ exec 9>"$LOCK_FILE"; } 2>/dev/null',
        'if ! { exec 9>"$LOCK_FILE"; } 2>/dev/null; then',
        'exec 9>"$LOCK_FILE"',
        "exec >>journal 2>&1",
        "exec bash autre.sh 2>/dev/null",
        "docker exec hostachy_api ls 2>/dev/null",
        "find . -exec rm -f {} + 2>/dev/null",
        "# exec 9>x 2>/dev/null",
        "a) exec 9>${L} ;;",
        "exec 9>x \\\n  || echo 2>/dev/null",
    ],
)
def test_les_formes_saines_passent(ligne):
    assert execs_qui_font_taire(ligne) == []


def test_aucun_script_ne_se_fait_taire_par_un_exec():
    scripts = fichiers_versionnes("*.sh")
    #  Cas zéro : une lecture qui ne trouverait presque rien rendrait un faux vert.
    assert len(scripts) >= 100, f"seulement {len(scripts)} scripts lus"
    fautes = {
        str(s.relative_to(RACINE)): lignes
        for s in scripts
        if (lignes := execs_qui_font_taire(s.read_text(encoding="utf-8", errors="replace")))
    }
    assert not fautes, (
        "`exec` sans commande qui fait taire tout le reste du script (écrire "
        f"`{{ exec 9>…; }} 2>/dev/null`) : {fautes}"
    )


# ── La prise du verrou de health-watch, jouée telle qu'elle est écrite ───────


def _prendre_le_verrou(tmp_path, *, partage=True, repli=True, ecrit=lambda bloc: bloc):
    """Le bloc du verrou, lu dans le script ; un verrou refusé = un dossier à sa place.
    `flock` n'existe pas sur tous les postes : ce qu'il lui faut, le descripteur 9 ouvert
    après le bloc, se prouve en y écrivant."""
    texte = HEALTH_WATCH.read_text(encoding="utf-8")
    debut = texte.index('LOCK_FILE="/tmp/health-watch.lock"')
    bloc = texte[debut : texte.index("# ── Nettoyage proactif", debut)]
    assert bloc.count("/tmp/") == 2 and "flock -n 9" in bloc, "le bloc du verrou a changé de forme"
    uid = subprocess.run(["id", "-u"], capture_output=True, text=True).stdout.strip()
    if not partage:
        (tmp_path / "health-watch.lock").mkdir()
    if not repli:
        (tmp_path / f"health-watch-rpi1-{uid}.lock").mkdir()
    script = (
        'set -uo pipefail\nSELF=rpi1\nlog() { echo "$*"; }\nflock() { :; }\n'
        + ecrit(bloc).replace("/tmp/", f"{tmp_path}/")
        + "\n{ : >&9; } 2>/dev/null && echo 'descripteur 9 ouvert'"
        + '\necho "verrou : ${LOCK_FILE##*/}"\ncommande_introuvable_4473\necho "la suite"\n'
    )
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True), uid


@pytest.mark.parametrize("partage", [True, False])
def test_une_erreur_apres_la_prise_du_verrou_arrive_au_journal(tmp_path, partage):
    joue, uid = _prendre_le_verrou(tmp_path, partage=partage)
    attendu = "health-watch.lock" if partage else f"health-watch-rpi1-{uid}.lock"
    assert joue.stdout.splitlines() == ["descripteur 9 ouvert", f"verrou : {attendu}", "la suite"]
    assert "commande_introuvable_4473" in joue.stderr
    #  Le refus du verrou partagé, attendu et repris, se tait : c'était un bruit en boucle.
    #  L'ancienne forme l'écrivait — `9>` échouait avant que `2>` ne s'applique.
    assert "health-watch.lock" not in joue.stderr


def test_un_verrou_pris_dans_un_sous_shell_se_voit(tmp_path):
    """`( exec 9>… ) 2>/dev/null` borne aussi le silence, et ferme le 9 : chaque passage
    s'arrêterait sur « Autre instance en cours »."""

    def en_sous_shell(bloc: str) -> str:
        assert bloc.count('{ exec 9>"$LOCK_FILE"; }') == 2
        return bloc.replace('{ exec 9>"$LOCK_FILE"; }', '( exec 9>"$LOCK_FILE" )')

    joue, _ = _prendre_le_verrou(tmp_path, ecrit=en_sous_shell)
    assert joue.stdout.splitlines() == ["verrou : health-watch.lock", "la suite"]


def test_sans_aucun_verrou_le_passage_s_arrete_en_le_disant(tmp_path):
    joue, _ = _prendre_le_verrou(tmp_path, partage=False, repli=False)
    assert joue.returncode == 0
    assert joue.stdout.startswith("Verrou inaccessible (") and "la suite" not in joue.stdout
    assert joue.stderr == ""

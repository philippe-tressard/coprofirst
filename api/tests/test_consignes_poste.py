"""Une consigne ne donne pas une commande que le poste ne sait pas jouer (#2935).

Le poste est un Mac depuis le 30/10/2026 : ni `pwsh` ni `powershell` n'y existent,
et la consigne globale demande l'outil Bash. Le 23/11/2026, deux skills donnaient
encore des blocs ```powershell (`Get-ChildItem … | Select-String`, `Copy-Item`) :
une session qui les suit échoue, ou réécrit la commande de mémoire.

Le poste Windows reste déclaré : un chemin ou un lanceur `.cmd` peut être NOMMÉ à
côté de celui du Mac. Ce qui est refusé, c'est la commande PowerShell donnée comme
la façon de faire.
"""

from __future__ import annotations

import pathlib
import re

from tests.conftest import depot_avec_une_copie_de_session, fichiers_versionnes

_RACINE = pathlib.Path(__file__).resolve().parents[2]

#: Les cmdlets PowerShell, et le bloc qui les annonce.
POWERSHELL = re.compile(r"```powershell|\b(?:Get-ChildItem|Select-String|Copy-Item|Set-Content)\b")

#: Les consignes qui en portent encore, et pourquoi. Une entrée qui ne sert plus
#: fait échouer le contrôle.
EXCEPTIONS: dict[str, str] = {}


def _consignes(racine: pathlib.Path = _RACINE) -> list[pathlib.Path]:
    """`CLAUDE.md` et les `.md` de `.claude/`, lus par git, jamais par le disque :
    au poste, `.claude/worktrees/` porte les copies des autres sessions (#3241)."""
    trouves = [racine / "CLAUDE.md", *fichiers_versionnes(".claude/*.md", racine=racine)]
    assert len(trouves) >= 8, "la portée des consignes a changé : le contrôle ne mesure plus rien"
    return trouves


def test_aucune_consigne_ne_donne_une_commande_powershell():
    fautes, inutiles = [], []
    for chemin in _consignes():
        relatif = chemin.relative_to(_RACINE).as_posix()
        lignes = [
            f"  {relatif}:{n}"
            for n, ligne in enumerate(chemin.read_text(encoding="utf-8").split("\n"), 1)
            if POWERSHELL.search(ligne)
        ]
        if relatif in EXCEPTIONS:
            if not lignes:
                inutiles.append(relatif)
            continue
        fautes += lignes
    assert not inutiles, f"exceptions qui ne servent plus (à retirer) : {inutiles}"
    assert not fautes, (
        "Une consigne donne une commande PowerShell, que le poste (Mac) ne sait pas "
        "jouer — l'écrire en `grep`/`rg`, `cp` :\n" + "\n".join(fautes)
    )


def test_la_copie_de_travail_d_une_autre_session_n_est_pas_lue(tmp_path):
    """Cas zéro (#3241) : au poste, `.claude/worktrees/` porte les copies des autres
    sessions, `node_modules` compris — un rejeu lancé du clone principal y lisait
    des README de paquets et rendait « La CI échouerait ». Une consigne neuve, pas
    encore committée, se lit."""
    suivis = {"CLAUDE.md": "x"} | {f".claude/skills/s{i}/SKILL.md": "x" for i in range(8)}
    copie = depot_avec_une_copie_de_session(tmp_path, suivis)
    (tmp_path / ".claude" / "neuve.md").write_text("x", encoding="utf-8")
    fautif = "Get-ChildItem -Recurse | Select-String motif"
    (copie / ".claude" / "brouillon.md").write_text(fautif, encoding="utf-8")
    (copie / "front" / "node_modules" / "paquet").mkdir(parents=True)
    (copie / "front" / "node_modules" / "paquet" / "README.md").write_text(fautif, encoding="utf-8")

    lus = {p.relative_to(tmp_path).as_posix() for p in _consignes(tmp_path)}

    assert {"CLAUDE.md", ".claude/neuve.md", ".claude/skills/s0/SKILL.md"} <= lus, lus
    assert not [p for p in lus if p.startswith(".claude/worktrees/")], lus


def test_le_motif_reconnait_un_bloc_et_une_cmdlet():
    assert POWERSHELL.search("```powershell")
    assert POWERSHELL.search("Copy-Item docs/manuel-utilisateur.html front/static/")
    assert not POWERSHELL.search("cp docs/manuel-utilisateur.html front/static/")
    assert set(EXCEPTIONS) <= {p.relative_to(_RACINE).as_posix() for p in _consignes()}

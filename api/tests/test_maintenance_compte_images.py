"""`maintenance.sh --compte-images` compte, et ne fait QUE cela (#4159).

Joué pour de vrai, avec un `curl` et un `docker` postiches qui notent chaque appel : la
maintenance entière purge, rote et poste un rapport ; l'option seule ne doit rien en faire. Une
option inconnue ne doit rien lancer du tout — sans ce refus, une faute de frappe déroulait tout.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess

import pytest

RACINE = pathlib.Path(__file__).resolve().parents[2]
REPONSE = '{"comptes":{"images_lues":4,"images_a_nettoyer_au_plus":3,"images_illisibles":0}}'


@pytest.fixture
def noeud(tmp_path):
    """Un dépôt de nœud posé à côté, et les deux commandes qu'il ne faut pas appeler pour vrai."""
    depot, outils, appels = tmp_path / "depot", tmp_path / "outils", tmp_path / "appels"
    shutil.copytree(RACINE / "scripts", depot / "scripts")
    script = depot / "scripts" / "exploitation" / "maintenance.sh"
    texte = script.read_text(encoding="utf-8")
    assert texte.count("\nREPO=/opt/5hostachy\n") == 1, "le chemin du dépôt a changé : INCONNU"
    script.write_text(texte.replace("\nREPO=/opt/5hostachy\n", f"\nREPO='{depot}'\n"), "utf-8")
    (depot / ".env").write_text("MAINTENANCE_KEY=cle-postiche\n", encoding="utf-8")
    outils.mkdir()
    for nom, corps in (
        ("curl", "printf '%s\\n200' \"$REPONSE_POSTICHE\""),
        ("docker", "exit 1"),
    ):
        outil = outils / nom
        #  `printf %s`, pas `echo` : le `\\n` du format de curl couperait la ligne d'appel.
        outil.write_text(f'#!/bin/sh\nprintf "%s\\n" "{nom} $*" >> "{appels}"\n{corps}\n', "utf-8")
        outil.chmod(0o755)

    def jouer(*arguments: str, reponse: str = REPONSE, cle: bool = True):
        if not cle:
            (depot / ".env").write_text("", encoding="utf-8")
        env = os.environ | {
            "PATH": f"{outils}{os.pathsep}{os.environ['PATH']}",
            "REPONSE_POSTICHE": reponse,
        }
        fait = subprocess.run(
            ["bash", str(script), *arguments],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return fait, appels.read_text("utf-8").splitlines() if appels.exists() else []

    return jouer


def test_l_option_compte_et_ne_fait_que_cela(noeud):
    fait, appels = noeud("--compte-images")
    assert fait.returncode == 0, fait.stderr
    assert '"images_lues":4,"images_a_nettoyer_au_plus":3' in fait.stdout
    assert len(appels) == 1, appels
    assert appels[0].startswith("curl ")
    assert "http://localhost/api/admin/maintenance/compte-images" in appels[0]


def test_un_compte_sans_total_se_dit_inconnu_avec_sa_cause(noeud):
    reponse = '{"comptes":{"images_lues":2},"erreurs":["limite de durée atteinte"]}'
    fait, _appels = noeud("--compte-images", reponse=reponse)
    assert fait.returncode == 1
    assert '"images_lues":2,"images_a_nettoyer_au_plus":"inconnu"' in fait.stdout
    assert "limite de durée atteinte" in fait.stdout


def test_sans_cle_rien_n_est_appele(noeud):
    fait, appels = noeud("--compte-images", cle=False)
    assert fait.returncode == 1 and "MAINTENANCE_KEY absente" in fait.stdout
    assert appels == []


@pytest.mark.parametrize("option", ["--compte-image", "--aide", "compte-images"])
def test_une_option_inconnue_ne_lance_rien(noeud, option):
    fait, appels = noeud(option)
    assert fait.returncode == 2 and "option inconnue" in fait.stderr
    assert appels == []

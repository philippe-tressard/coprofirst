"""Aucun secret dans le dépôt, qui est public (`scripts/ci/secrets_versionnes.py`).

La règle est éprouvée sur les formes de fuite de CE projet : une ligne de `.env` collée, une
adresse de base avec son mot de passe, une clé privée, le jeton du tunnel. Les fausses clés
s'assemblent à l'exécution : écrites ici, elles feraient refuser le push par GitHub.
"""

from __future__ import annotations

import re
import secrets
import shutil
import subprocess
import sys

import pytest

from app.utils import reglages_carte
from tests.conftest import fichiers_versionnes, racine_depot

sys.path.insert(0, str(racine_depot() / "scripts" / "ci"))
import secrets_versionnes as controle  # noqa: E402
from aides_autotest import git_jetable  # noqa: E402

NOMS = controle.noms_des_secrets()
FICHE = racine_depot() / "docs" / "remplacer-une-cle.md"


def _tirage() -> str:
    """Un secret comme le produit `openssl rand` — avec un chiffre, sans quoi ce n'en est pas un."""
    return "a7" + secrets.token_hex(24)


#: Une fuite réelle, sa forme écrite à l'exécution.
FUITES = {
    "ligne de .env": lambda: f"WHATSAPP_API_KEY={_tirage()}",
    "réglage du compose": lambda: f"  - PG_REPLICATION_PASSWORD={_tirage()}",
    "adresse de base": lambda: f"postgresql+psycopg://copro:{_tirage()}@postgres:5432/copro",
    "clé privée": lambda: "-----BEGIN " + "PRIVATE KEY-----\n" + secrets.token_hex(32),
    "clé privée sur une ligne": lambda: (
        "-----BEGIN " + "EC PRIVATE KEY-----\\n" + secrets.token_hex(32)
    ),
    "jeton du tunnel": lambda: "ey" + "J" + secrets.token_hex(60),
    "jeton GitHub": lambda: "gh" + "p_" + secrets.token_hex(20),
}


def _natures(chemin: str, texte: str) -> list[str]:
    return [nature for _, nature, _ in controle.secrets_du_texte(chemin, texte, NOMS)]


def test_les_secrets_du_projet_portent_le_nom_du_env():
    """`reglages_environnement.json` les écrit en minuscules ; un `.env`, en majuscules."""
    assert {"SECRET_KEY", "MAINTENANCE_KEY", "POSTGRES_PASSWORD"} <= set(NOMS)
    assert all(nom == nom.upper() for nom in NOMS)


@pytest.mark.parametrize("fuite", FUITES)
@pytest.mark.parametrize("chemin", ["docs/note.md", "api/tests/test_x.py"])
def test_une_fuite_est_vue_partout_meme_dans_un_test(fuite, chemin):
    assert _natures(chemin, FUITES[fuite]())


def test_un_nom_de_secret_quelconque_est_vu_hors_des_tests():
    ligne = f'jeton_du_service = "{_tirage()}"'
    assert _natures("api/app/service.py", ligne)
    assert _natures("infra/service.yml", f"service_token: {_tirage()}")
    #  Les tests inventent des jetons : la règle par le nom n'y vaut pas.
    assert not _natures("api/tests/test_service.py", ligne)


@pytest.mark.parametrize(
    "ligne",
    [
        "SECRET_KEY=changez-cette-valeur-secrete-en-production-min-32-chars",
        "MAINTENANCE_KEY=",
        "MAIL_PASSWORD=${MAIL_PASSWORD:-}",
        "postgresql+psycopg://coprofirst:<POSTGRES_PASSWORD>@postgres:5432/coprofirst",
        "-----BEGIN PRIVATE KEY-----",
        "    cle: Ed25519PrivateKey,",
        "    jeton = present_ou_404(",
        "SSH_NOEUDS_CLE=/root/.ssh/id_ed25519_bascule",
    ],
)
def test_une_valeur_d_exemple_ou_un_nom_technique_se_tait(ligne):
    assert not _natures("scripts/x.sh", ligne)


def test_le_refus_ne_montre_jamais_la_valeur(tmp_path, capsys, monkeypatch):
    valeur = _tirage()
    git = _depot(tmp_path, {"note.txt": f"SECRET_KEY={valeur}\n"})
    git("add", ".")
    monkeypatch.chdir(tmp_path)
    assert controle.main(["--index"]) == 1
    dit = capsys.readouterr()
    assert "note.txt:1" in dit.err and valeur not in dit.err + dit.out


def test_aucun_secret_dans_le_depot():
    textes = [(c, (racine_depot() / c).read_bytes()) for c in fichiers_versionnes(relatifs=True)]
    trouves, lus = controle.relever(textes, NOMS)
    #  Cas zéro (`standards/04` §2).
    assert lus > 2_000, f"{lus} fichiers lus : INCONNU"
    fautes = [f"{c}:{ligne} — {n}" for c, ligne, n, e in trouves if (c, e) not in controle.ADMIS]
    assert not fautes, (
        "Secret dans un dépôt PUBLIC — le remplacer (docs/remplacer-une-cle.md), puis le "
        "retirer :\n  " + "\n  ".join(fautes)
    )
    perimes = set(controle.ADMIS) - {(c, e) for c, _, _, e in trouves}
    assert not perimes, f"ADMIS ne sert plus : {sorted(perimes)}"


# ── Le hook, pour de vrai ──────────────────────────────────────────────────────


def _depot(dossier, fichiers: dict[str, str]):
    """Un dépôt jetable qui porte le contrôle, comme le nôtre."""
    racine = racine_depot()
    for chemin in (
        "scripts/ci/secrets_versionnes.py",
        "scripts/ci/scans_fichiers.py",
        "scripts/ci/aides_autotest.py",
        "scripts/poste/verifier-fins-de-ligne.py",
        "scripts/poste/lib_console.py",
        controle._REGLAGES,
    ):
        (dossier / chemin).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(racine / chemin, dossier / chemin)
    subprocess.run(["git", "init", "-q", str(dossier)], check=True)
    git = git_jetable(str(dossier), f"core.hooksPath={racine / '.githooks'}")
    for chemin, texte in fichiers.items():
        (dossier / chemin).write_text(texte, encoding="utf-8")
    return git


def test_le_hook_refuse_le_commit_d_un_secret_et_laisse_passer_le_reste(tmp_path, monkeypatch):
    monkeypatch.setenv("ALLOW_STALE", "1")
    git = _depot(tmp_path, {"config.txt": f"POSTGRES_PASSWORD={_tirage()}\n"})
    git("add", "config.txt")
    with pytest.raises(subprocess.CalledProcessError) as refus:
        git("commit", "-m", "fuite")
    assert "Commit refusé" in refus.value.stderr.decode()
    #  Le secret sort du DISQUE mais reste dans l'index : c'est l'index que le commit publie.
    (tmp_path / "config.txt").write_text("POSTGRES_PASSWORD=\n", encoding="utf-8")
    with pytest.raises(subprocess.CalledProcessError):
        git("commit", "-m", "encore")
    git("add", "config.txt")
    git("commit", "-m", "propre")


def test_hors_d_un_depot_le_verdict_est_inconnu(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    monkeypatch.chdir(tmp_path)
    assert controle.main([]) == 3
    assert "INCONNU" in capsys.readouterr().err


# ── La fiche de remplacement ───────────────────────────────────────────────────


def test_chaque_secret_a_sa_ligne_dans_la_fiche_de_remplacement():
    """Un secret qui fuit se remplace dans l'heure : la marche à suivre est écrite avant."""
    assert len(NOMS) >= 15, f"{len(NOMS)} secrets lus : INCONNU"
    lignes = {
        nom
        for ligne in FICHE.read_text(encoding="utf-8").splitlines()
        if ligne.startswith("|")
        for nom in re.findall(r"`(\w+)`", ligne.split("|")[1])
    }
    #  Ceux de la base (`config_site`) se changent à l'écran : la fiche dit lequel.
    en_base = {
        cle for cle, nature in reglages_carte.TYPES.items() if nature == reglages_carte.SECRET
    }
    assert en_base, "aucun secret en base lu : INCONNU"
    absents = sorted((set(NOMS) | en_base) - lignes)
    assert not absents, f"Secrets sans ligne dans {FICHE.name} : {absents}"

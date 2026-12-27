"""Les fichiers des apps se lisent par deux voies, et une panne de l'une ne rougit rien (#4118).

Le 26/12/2026, des 503 de raw.githubusercontent.com ont rougi trois PR malgré quatre essais :
le contrôle y lisait seize fichiers un à un. Un `git fetch` par app les rend tous ; `raw`
n'est plus que le repli. Ce qui se tient ici, contre un vrai dépôt git local :

- l'une des deux voies en panne, l'autre juge ; les deux : INCONNU (2), jamais OK ;
- une RÉPONSE — étiquette, commit ou fichier absent, plancher différent — ne se cherche pas
  par l'autre voie : elle ne se réessaie pas jusqu'au vert.
"""

from __future__ import annotations

import io
import subprocess
import urllib.error

import pytest

from app.contrat import annonces as an
from app.contrat import circulation as circ
from tests.aides_remontees_bug import importer_script

APP = "coprofirst-android"
ETIQUETTE, PLANCHER = "v0.9.1", "v4.5.0"


def _git(depot, *args: str) -> str:
    identite = ("-c", "user.name=Essai", "-c", "user.email=essai@exemple.test")
    return subprocess.run(
        ["git", "-C", str(depot), *identite, "-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def app_publiee(tmp_path):
    """Le dépôt de l'app : une version étiquetée, puis un commit que rien n'étiquette."""
    depot = tmp_path / "distant" / f"{APP}.git"
    (depot / "contrat").mkdir(parents=True)
    _git(depot, "init", "--quiet")
    for etiquette in (ETIQUETTE, None):
        (depot / "contrat" / "plancher.env").write_text(f"PLANCHER={PLANCHER}\n# {etiquette}\n")
        _git(depot, "add", "-A")
        _git(depot, "commit", "--quiet", "-m", "essai")
        if etiquette:
            _git(depot, "tag", etiquette)
    return depot


@pytest.fixture
def script(monkeypatch, app_publiee):
    """Le contrôle sur ce dépôt ; `raw` rend 503 tant qu'un test n'en décide pas autrement."""
    module = importer_script(monkeypatch, "check_versions_en_circulation")
    import reessai

    monkeypatch.setattr(module, "DEPOT_DES_APPS", f"file://{app_publiee.parent}/{{app}}.git")
    monkeypatch.setattr(reessai.time, "sleep", lambda _s: None)
    monkeypatch.setattr(an, "ANNONCEES", ())
    module.lectures_raw = []
    raw(module, monkeypatch, 503)
    declarer(monkeypatch, PLANCHER)
    return module


def raw(module, monkeypatch, reponse: int | str) -> None:
    def ouvrir(url, timeout):
        module.lectures_raw.append(url)
        if isinstance(reponse, int):
            raise urllib.error.HTTPError(url, reponse, "Backend.max_conn reached", {}, None)
        return io.BytesIO(reponse.encode())

    monkeypatch.setattr(module.urllib.request, "urlopen", ouvrir)


def declarer(monkeypatch, plancher: str, etiquette: str = ETIQUETTE) -> None:
    v = circ.VersionPubliee(APP, etiquette[1:], plancher, "essai", etiquette, "essai")
    monkeypatch.setattr(circ, "EN_CIRCULATION", (v,))


def couper_git(module, monkeypatch) -> list[tuple[str, ...]]:
    """`git fetch` ne répond plus ; rend les essais relevés."""
    essais, vrai = [], module._git

    def git(*args: str) -> str:
        if "fetch" in args:
            essais.append(args)
            raise module.Inconnu("git fetch : The requested URL returned error: 503")
        return vrai(*args)

    monkeypatch.setattr(module, "_git", git)
    return essais


def test_raw_en_panne_l_app_se_lit_par_git(script):
    """Les trois rouges du 26/12/2026 : `raw` rend 503 sans fin."""
    assert script.greffes_hors_depot() == []
    assert script.lectures_raw == []


def test_un_seul_fetch_par_app(script, monkeypatch, app_publiee):
    _git(app_publiee, "tag", "v0.9.2")
    versions = tuple(
        circ.VersionPubliee(APP, n, PLANCHER, "essai", f"v{n}", "essai") for n in ("0.9.1", "0.9.2")
    )
    monkeypatch.setattr(circ, "EN_CIRCULATION", versions)
    vrai, fetchs = script._git, []
    monkeypatch.setattr(
        script, "_git", lambda *a: (fetchs.append(a) if "fetch" in a else None, vrai(*a))[1]
    )
    assert script.greffes_hors_depot() == []
    assert len(fetchs) == 1


def test_git_en_panne_l_app_se_lit_sur_raw(script, monkeypatch):
    essais = couper_git(script, monkeypatch)
    raw(script, monkeypatch, f"PLANCHER={PLANCHER}\n")
    assert script.greffes_hors_depot() == []
    assert len(essais) == script.ESSAIS
    assert len(script.lectures_raw) == 1


def test_les_deux_voies_en_panne_rendent_inconnu(script, monkeypatch, capsys):
    couper_git(script, monkeypatch)
    monkeypatch.setattr(script, "etiquettes", lambda app: {ETIQUETTE: "a" * 40})
    monkeypatch.setattr(circ, "APPS", (APP,))
    monkeypatch.setattr(script, "planchers_faux", lambda: [])
    monkeypatch.setattr(script, "greffes_fausses", lambda: [])
    monkeypatch.setattr(script.sys, "argv", ["controle"])
    assert script.main() == 2
    sortie = capsys.readouterr().out
    (verdict,) = [ligne for ligne in sortie.splitlines() if ligne.startswith("INCONNU")]
    repli = script.SOURCE_DE_L_APP.format(
        app=APP, revision=ETIQUETTE, chemin="contrat/plancher.env"
    )
    assert "git fetch" in verdict, "la première voie n'est pas nommée"
    assert repli in verdict, "le repli n'est pas nommé"
    assert "OK —" not in sortie


def test_un_plancher_different_reste_un_ecart(script, monkeypatch):
    """`raw` dirait ce qu'on attend : il n'est pas consulté."""
    raw(script, monkeypatch, "PLANCHER=v4.6.0\n")
    declarer(monkeypatch, "v4.6.0")
    (ecart,) = script.greffes_hors_depot()
    assert PLANCHER in ecart
    assert script.lectures_raw == []


def test_une_etiquette_un_commit_ou_un_fichier_absent_ne_se_cherchent_pas_ailleurs(
    script, monkeypatch, app_publiee
):
    raw(script, monkeypatch, f"PLANCHER={PLANCHER}\n")
    (app_publiee / "contrat" / "plancher.env").unlink()
    _git(app_publiee, "commit", "--quiet", "-am", "sans plancher")
    _git(app_publiee, "tag", "v0.9.3")
    absent = an.Annonce(APP, "v0.9.4", "a" * 40, "2026-12-26")
    for etiquette, attendues in (("v0.9.2", ()), ("v0.9.3", ()), ("v0.9.4", (absent,))):
        declarer(monkeypatch, PLANCHER, etiquette)
        with pytest.raises(script.Inconnu):
            script.greffes_hors_depot(attendues)
        assert script.lectures_raw == [], etiquette


def test_une_version_annoncee_se_lit_a_son_commit(script, monkeypatch, app_publiee):
    declarer(monkeypatch, PLANCHER, "v0.9.2")
    annonce = an.Annonce(APP, "v0.9.2", _git(app_publiee, "rev-parse", "HEAD"), "2026-12-26")
    assert script.greffes_hors_depot((annonce,)) == []
    assert script.lectures_raw == []

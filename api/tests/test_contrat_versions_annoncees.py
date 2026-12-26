"""Une version d'app se déclare AVANT son étiquette, sans rien laisser passer (#4008).

L'étiquette posée d'abord fait rougir la CI de toute PR du site jusqu'à la déclaration ;
déclarer d'abord était refusé, faute d'étiquette à lire. Une version ANNONCÉE
(`app/contrat/annonces.py`) se lit au commit qui la portera. Ce que le contrôle doit tenir
dans les deux sens, éprouvé sur le script entier (sa sortie et son code), réseau simulé :

- une étiquette sans déclaration reste un écart ; une déclaration sans étiquette ni annonce
  aussi ;
- une annonce en attente passe, et se DIT ;
- étiquetée ailleurs que promis, échue ou mal écrite : un écart ;
- un commit que le dépôt de l'app ne rend pas : INCONNU, jamais OK.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.contrat import annonces as an
from app.contrat import circulation as circ
from app.utils import horloge
from tests.aides_remontees_bug import importer_script

APP = "coprofirst-android"
PROMIS, AUTRE = "a" * 40, "b" * 40
LE = "2026-12-24"


def _version(version: str) -> circ.VersionPubliee:
    return circ.VersionPubliee(APP, version, "v4.5.0", "essai", f"v{version}", "essai")


@pytest.fixture
def script(monkeypatch):
    return importer_script(monkeypatch, "check_versions_en_circulation")


@pytest.fixture
def controle(script, monkeypatch, capsys):
    """Joue le script sur une 0.9.1 étiquetée et une 0.9.2 déclarée ; rend (code, sortie)."""

    def jouer(
        etiquettes: dict[str, str],
        *,
        annonces: tuple[an.Annonce, ...] = (),
        lisibles: tuple[str, ...] = ("v0.9.1", "v0.9.2", PROMIS),
        jour: date = date(2026, 12, 24),
        declarees: tuple[str, ...] = ("0.9.1", "0.9.2"),
        plancher: str = "v4.5.0",
    ) -> tuple[int, str]:
        class Sources:
            def __init__(self, app: str, *_a) -> None:
                assert app == APP

            def lire(self, revision: str, chemin: str) -> str:
                if revision not in lisibles:
                    raise script.Inconnu(f"{revision}:{chemin} : absent")
                return f"PLANCHER={plancher}\n"

        monkeypatch.setattr(circ, "EN_CIRCULATION", tuple(map(_version, declarees)))
        monkeypatch.setattr(an, "ANNONCEES", annonces)
        monkeypatch.setattr(horloge, "aujourd_hui", lambda: jour)
        monkeypatch.setattr(script, "etiquettes", lambda app: etiquettes if app == APP else {})
        monkeypatch.setattr(script, "planchers_faux", lambda: [])
        monkeypatch.setattr(script, "greffes_fausses", lambda: [])
        monkeypatch.setattr(script, "SourcesDeLApp", Sources)
        monkeypatch.setattr(script.sys, "argv", ["controle"])
        code = script.main()
        return code, capsys.readouterr().out

    return jouer


def _annonce(**champs) -> an.Annonce:
    return an.Annonce(**{"app": APP, "etiquette": "v0.9.2", "commit": PROMIS, "le": LE} | champs)


SANS = {"v0.9.1": AUTRE}
AVEC = {**SANS, "v0.9.2": PROMIS}


def test_une_version_annoncee_passe_et_se_dit(controle):
    code, sortie = controle(SANS, annonces=(_annonce(),))
    assert code == 0, sortie
    assert f"{APP} v0.9.2 : déclarée, pas encore étiquetée" in sortie
    assert "échéance le 07/01/2027" in sortie
    (verdict,) = [ligne for ligne in sortie.splitlines() if ligne.startswith("OK")]
    assert "1 déclarée, pas encore étiquetée" in verdict


def test_etiquetee_au_commit_promis_elle_devient_ordinaire(controle):
    """Poser l'étiquette ne doit rien faire rougir : c'est tout l'objet de l'annonce —
    même longtemps après, et sans avoir retiré l'annonce."""
    code, sortie = controle(AVEC, annonces=(_annonce(),), jour=date(2027, 6, 1))
    assert code == 0, sortie
    assert "pas encore étiquetée" not in sortie


def test_une_etiquette_sans_declaration_reste_un_ecart(controle):
    code, sortie = controle(AVEC, declarees=("0.9.1",))
    assert code == 1
    assert "v0.9.2 : étiquette d'une version distribuée, sans entrée" in sortie


def test_une_annonce_ne_vaut_pas_declaration(controle):
    """L'annonce seule ne fige aucun contrat : l'étiquette posée ne serait protégée par rien."""
    for etiquettes in (SANS, AVEC):
        code, sortie = controle(etiquettes, annonces=(_annonce(),), declarees=("0.9.1",))
        assert code == 1
        assert "annoncée sans entrée dans EN_CIRCULATION" in sortie


def test_une_declaration_sans_etiquette_ni_annonce_reste_un_ecart(controle):
    _, sortie = controle(SANS)
    assert "ÉCART" in sortie and "déclarée, mais aucune étiquette ne la porte" in sortie
    assert "OK" not in sortie


def test_etiquetee_sur_un_autre_commit_elle_est_refusee(controle):
    code, sortie = controle({**SANS, "v0.9.2": AUTRE}, annonces=(_annonce(),))
    assert code == 1
    assert "étiquetée sur bbbbbbb, annoncée sur aaaaaaa" in sortie


def test_une_annonce_echue_est_refusee_et_pas_la_veille(controle):
    assert controle(SANS, annonces=(_annonce(),), jour=date(2027, 1, 7))[0] == 0
    code, sortie = controle(SANS, annonces=(_annonce(),), jour=date(2027, 1, 8))
    assert code == 1
    assert "annonce échue le 07/01/2027" in sortie


def test_une_annonce_mal_ecrite_est_refusee(controle):
    """Un commit abrégé ou une branche bougent ; une date à venir repousserait l'échéance."""
    for fautive in ({"commit": "aaaaaaa"}, {"commit": "main"}, {"le": "2027-03-01"}):
        code, sortie = controle(SANS, annonces=(_annonce(**fautive),))
        assert code != 0 and "ÉCART" in sortie, fautive
    code, sortie = controle(SANS, annonces=(_annonce(), _annonce()))
    assert code == 1 and "annoncée deux fois" in sortie


def test_une_date_illisible_est_un_ecart_et_n_en_cache_aucun(controle):
    """« 24/12/2026 » est la forme de `VersionSortie` : l'erreur la plus probable."""
    code, sortie = controle({**SANS, "v0.9.3": AUTRE}, annonces=(_annonce(le="24/12/2026"),))
    assert code == 1
    assert "date « 24/12/2026 » illisible" in sortie
    assert "v0.9.3 : étiquette d'une version distribuée, sans entrée" in sortie


def test_le_plancher_se_lit_au_commit_annonce(controle):
    """Déclarer un autre plancher que celui de l'app la jugerait contre ce qu'elle n'a pas
    compilé : l'annonce ne dispense pas de cette lecture."""
    code, sortie = controle(SANS, annonces=(_annonce(),), plancher="v4.6.0")
    assert code == 1
    assert f"« v4.6.0 » à l'étiquette {PROMIS}" in sortie


def test_un_commit_illisible_rend_inconnu(controle):
    code, sortie = controle(SANS, annonces=(_annonce(),), lisibles=("v0.9.1",))
    assert code == 2
    assert "INCONNU" in sortie and "OK" not in sortie


def test_les_etiquettes_se_lisent_avec_leur_commit(script, monkeypatch):
    """Une étiquette annotée désigne un objet : c'est le commit derrière (`^{}`) qui compte."""
    lignes = f"{AUTRE}\trefs/tags/v0.9.1\n{'c' * 40}\trefs/tags/v0.9.2\n{PROMIS}\trefs/tags/v0.9.2^{{}}\n"
    monkeypatch.setattr(script, "_git", lambda *a: lignes)
    assert script.etiquettes(APP) == {"v0.9.1": AUTRE, "v0.9.2": PROMIS}


def test_les_annonces_reelles_sont_bien_formees():
    """Hors réseau : la forme seule. Leur étiquette et leur commit se vérifient en CI."""
    declarees = {(v.app, v.etiquette) for v in circ.EN_CIRCULATION}
    assert an.mal_ecrites(an.ANNONCEES, declarees, horloge.aujourd_hui()) == []

"""Le silence de l'alerte de CI vaut pour une CAUSE, pas pour le ticket (coprofirst-ios#841).

`standards/07` §3 : deux causes en une heure écrivent deux fois, la même n'écrit qu'une,
et un commentaire écrit à la main ne prolonge rien. L'alerte comparait 12 h à la dernière
modification du ticket : un rouge neuf se taisait derrière celui de la veille, et plus on
suivait une panne dans son ticket, moins l'alerte parlait.

La règle et les cas sont ceux du site (`scripts/signaler-echec-ci.py`, coprofirst-site) ;
seule la lecture de ce qui est tombé diffère : ici l'API des Actions et les tests rangés
par les lanceurs, là le contexte `steps`, qui exige un `id` à chaque pas.

GitHub est simulé (`GitHub`) : un ticket, ses commentaires datés, les étapes du job.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest

from tests.conftest import racine_depot

RACINE = racine_depot()
sys.path.insert(0, str(RACINE / "scripts" / "ci"))

import signaler_echec_ci as alerte  # noqa: E402

T0 = datetime(2026, 12, 27, 8, tzinfo=timezone.utc)
ROBOT = "github-actions[bot]"
LINT, TYPES = "Lint du front", "Vérification des types"


class GitHub:
    """Les seuls appels que l'alerte fait à `gh` ; tout autre fait échouer l'essai."""

    def __init__(self):
        self.heure = T0
        self.tickets: list[dict] = []
        self.etapes: list[str] | None = []
        self.commentaires_en_panne = False
        self.course: dict | None = None  # un ticket posé par un autre job, pendant le nôtre

    def ecrit(self, numero: int, texte: str, auteur: str = ROBOT) -> None:
        ticket = next(t for t in self.tickets if t["number"] == numero)
        ticket["comments"].append(self._ecrit(texte, auteur))

    def _ecrit(self, texte: str, auteur: str) -> dict:
        return {"body": texte, "user": {"login": auteur}, "created_at": self._date()}

    def _date(self) -> str:
        return self.heure.strftime("%Y-%m-%dT%H:%M:%SZ")

    def ouvre(self, numero: int, titre: str, texte: str, auteur: str = ROBOT) -> None:
        self.tickets.append(
            {"number": numero, "title": titre, "comments": [], "ferme": False}
            | self._ecrit(texte, auteur)
        )

    def __call__(self, args: list[str]) -> str:
        if args[:2] == ["issue", "list"]:
            return json.dumps([t for t in self.tickets if not t["ferme"]])
        if args[:2] == ["issue", "create"]:
            if self.course:
                self.ouvre(**self.course)
                self.course = None
            numero = 100 + len(self.tickets)
            self.ouvre(numero, args[args.index("--title") + 1], args[args.index("--body") + 1])
            return f"https://github.com/o/d/issues/{numero}\n"
        if args[:2] == ["issue", "comment"]:
            self.ecrit(int(args[2]), args[args.index("--body") + 1])
            return ""
        if args[:2] == ["issue", "close"]:
            next(t for t in self.tickets if t["number"] == int(args[2]))["ferme"] = True
            return ""
        chemin = next(a for a in args if a.startswith("repos/"))
        if "/actions/runs/" in chemin:
            if self.etapes is None:
                raise subprocess.CalledProcessError(1, "gh")
            pas = [{"name": e, "conclusion": "failure"} for e in self.etapes]
            pas += [{"name": "checkout", "conclusion": "success"}]
            pas += [{"name": "Alerte d'échec", "conclusion": None}]
            autre = {"runner_name": "autre", "steps": [{"name": "x", "conclusion": "failure"}]}
            return json.dumps({"jobs": [autre, {"runner_name": "le mien", "steps": pas}]})
        if self.commentaires_en_panne:
            raise subprocess.CalledProcessError(1, "gh")
        numero = int(chemin.split("?")[0].split("/")[4])
        ticket = next(t for t in self.tickets if t["number"] == numero)
        return json.dumps([ticket["comments"]] if "/comments" in chemin else ticket)

    @property
    def ecritures(self) -> int:
        """Ce que l'alerte a écrit : un ticket ouvert, ou un commentaire."""
        ecrits = [e for t in self.tickets for e in (t, *t["comments"])]
        return sum(e["user"]["login"] == ROBOT for e in ecrits)


@pytest.fixture
def github():
    return GitHub()


@pytest.fixture
def rouge(github, tmp_path):
    """Un rouge de `main` : l'étape tombée, et les tests tombés s'il y en a."""

    def joue(etape: str | None, *tests: str, job: str = "build", apres: timedelta = timedelta(0)):
        github.heure += apres
        github.etapes = None if etape is None else [etape]
        temp = tmp_path / github.heure.strftime("%d%H%M") / job
        temp.mkdir(parents=True, exist_ok=True)
        if tests:
            (temp / alerte.TESTS_TOMBES).write_text("\n".join(tests) + "\n", encoding="utf-8")
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": alerte.PRODUCTION,
            "GITHUB_REPOSITORY": "o/d",
            "GITHUB_WORKFLOW": "CI",
            "GITHUB_JOB": job,
            "GITHUB_RUN_ID": "42",
            "GITHUB_SHA": "abcdef0123",
            "RUNNER_NAME": "le mien",
            "RUNNER_TEMP": str(temp),
        }
        code = alerte.signaler(env, github, dormir=lambda s: None, maintenant=github.heure)
        assert code == 0
        return github.ecritures

    return joue


HEURE = timedelta(hours=1)


def test_deux_causes_en_une_heure_ecrivent_deux_fois(rouge):
    assert rouge(LINT) == 1
    assert rouge(TYPES, apres=HEURE) == 2


def test_la_meme_cause_en_une_heure_n_ecrit_qu_une_fois(rouge):
    assert rouge(LINT) == 1
    assert rouge(LINT, apres=HEURE) == 1


def test_la_meme_cause_treize_heures_apres_reparle(rouge):
    assert rouge(LINT) == 1
    assert rouge(LINT, apres=timedelta(hours=13)) == 2


def test_chaque_cause_a_son_silence(rouge):
    """a, b, puis a : la seconde n'efface pas le silence de la première."""
    rouge(LINT)
    assert rouge(TYPES, apres=HEURE) == 2
    assert rouge(LINT, apres=HEURE) == 2


def test_la_meme_etape_d_un_autre_job_est_une_autre_cause(rouge):
    assert rouge(LINT) == 1
    assert rouge(LINT, job="e2e", apres=HEURE) == 2


def test_un_commentaire_a_la_main_ne_prolonge_pas_le_silence(rouge, github):
    rouge(LINT)
    github.heure += timedelta(hours=11)
    github.ecrit(100, "Je regarde ce rouge.", auteur="une-personne")
    assert rouge(LINT, apres=timedelta(hours=2)) == 2


def test_un_commentaire_a_la_main_ne_tait_pas_une_autre_cause(rouge, github):
    rouge(LINT)
    github.ecrit(100, "Je regarde ce rouge.", auteur="une-personne")
    assert rouge(TYPES, apres=HEURE) == 2


def test_le_silence_se_compte_par_cause(rouge):
    """Une autre cause, signalée entre-temps, ne rallonge pas le silence de la première."""
    rouge(LINT)
    rouge(TYPES, apres=timedelta(hours=11))
    assert rouge(LINT, apres=timedelta(hours=2)) == 3


def test_deux_tests_de_la_meme_etape_sont_deux_causes(rouge):
    assert rouge("Lancer pytest", "tests/test_a.py::test_un") == 1
    assert rouge("Lancer pytest", "tests/test_b.py::test_deux", apres=HEURE) == 2
    assert rouge("Lancer pytest", "tests/test_a.py::test_un", apres=HEURE) == 2


def test_un_test_neuf_parmi_des_connus_ecrit(rouge):
    rouge("Lancer pytest", "a::un", "a::deux")
    assert rouge("Lancer pytest", "a::deux", apres=HEURE) == 1
    assert rouge("Lancer pytest", "a::deux", "a::trois", apres=HEURE) == 2


def test_une_suite_entiere_tombee_a_l_etape_pour_cause(rouge, github):
    """Des milliers d'empreintes feraient refuser le corps par GitHub : l'alerte se tairait."""
    rouge("Lancer pytest", *(f"tests/test_a.py::test_{i}" for i in range(6000)))
    assert "`build / Lancer pytest`" in github.tickets[0]["body"]
    assert len(github.tickets[0]["body"]) < 65_536


def test_une_cause_illisible_ecrit_et_le_dit(rouge, github):
    rouge(None)
    assert rouge(None, apres=HEURE) == 2
    assert (
        "illisible : l'étape tombée n'a pas pu être lue"
        in github.tickets[0]["comments"][-1]["body"]
    )


def test_des_commentaires_illisibles_n_eteignent_pas_l_alerte(rouge, github):
    rouge(LINT)
    github.commentaires_en_panne = True
    assert rouge(LINT, apres=HEURE) == 2


def test_un_ticket_d_avant_ce_lot_n_a_pas_de_cause_connue(rouge, github):
    github.ouvre(100, alerte.titre("CI"), "Le workflow « CI » a échoué.")
    assert rouge(LINT, apres=HEURE) == 2


def test_une_marque_recopiee_par_un_tiers_ne_tait_rien(rouge, github):
    """Le dépôt est public : n'importe qui peut écrire la marque dans un commentaire."""
    rouge(LINT)
    github.heure += timedelta(hours=11)
    github.ecrit(100, github.tickets[0]["body"], auteur="un-tiers")
    assert rouge(LINT, apres=timedelta(hours=2)) == 2


def test_la_cause_se_lit_dans_l_ecriture(rouge, github):
    rouge(LINT)
    assert f"`build / {LINT}`" in github.tickets[0]["body"]
    rouge("Lancer pytest", "tests/test_a.py::test_un", apres=HEURE)
    assert "`build / tests/test_a.py::test_un`" in github.tickets[0]["comments"][0]["body"]


def test_le_doublon_ferme_reporte_sa_cause_sur_le_ticket_garde(rouge, github):
    """Deux jobs créent leur ticket à la même seconde (#3665) : le nôtre se ferme, et sa
    cause, que le ticket gardé ne porte pas, s'y écrit."""
    github.course = {"numero": 99, "titre": alerte.titre("CI"), "texte": "autre job"}
    rouge(LINT)
    garde, notre = github.tickets
    assert (garde["ferme"], notre["ferme"]) == (False, True)
    assert [f"`build / {LINT}`" in c["body"] for c in garde["comments"]] == [True]


def test_une_pr_n_ecrit_rien(github, tmp_path):
    env = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_REPOSITORY": "o/d",
    }
    assert alerte.signaler(env | {"RUNNER_NAME": "le mien"}, github) == 0
    assert github.tickets == []


# ── Les tests tombés : qui les range pour l'alerte ───────────────────────────


def test_les_tests_tombes_se_lisent_dans_le_bilan_de_pytest(tmp_path):
    bilan = (
        "FAILED tests/test_a.py::test_un[é-1] - AssertionError: x - y\n"
        "ERROR tests/test_b.py::test_deux\n"
        "ERROR tests/test_c.py - ImportError\n"
        "ERROR    app.utils.x:x.py:12 affaire 7f3a\n"
        "2 failed, 5 passed in 3.1s\nFAILED_ailleurs\n"
    )
    alerte.retenir(bilan, {"RUNNER_TEMP": str(tmp_path)})
    alerte.retenir("FAILED tests/test_c.py::test_trois - x\n", {"RUNNER_TEMP": str(tmp_path)})
    assert alerte.tests_tombes({"RUNNER_TEMP": str(tmp_path)}) == [
        "tests/test_a.py::test_un[é-1]",
        "tests/test_b.py::test_deux",
        "tests/test_c.py",
        "tests/test_c.py::test_trois",
    ]
    alerte.retenir(bilan, {})  # hors de la CI : rien à ranger, rien qui lève


@pytest.mark.parametrize("script", ["mesure-postgresql.sh", "balayages.sh"])
def test_chaque_lanceur_de_pytest_range_ses_tests_tombes(script):
    texte = (RACINE / "scripts" / "ci" / script).read_text(encoding="utf-8")
    assert "signaler_echec_ci.py" in texte and "--retenir" in texte


def test_playwright_range_ses_tests_tombes_au_meme_endroit():
    rapport = (RACINE / "front" / "e2e" / "rapport-tests-tombes.ts").read_text(encoding="utf-8")
    config = (RACINE / "front" / "playwright.config.ts").read_text(encoding="utf-8")
    assert f"'{alerte.TESTS_TOMBES}'" in rapport and "RUNNER_TEMP" in rapport
    assert "['./e2e/rapport-tests-tombes.ts']" in config

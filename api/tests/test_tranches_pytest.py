"""Couper la suite pytest en tranches ne perd aucun test, et ne verdit rien à tort (#4063).

Deux checks REQUIS de `main` portent la suite : « Tests Python (pytest) » (`ci.yml`) et
« Suite pytest sur PostgreSQL » (`postgresql.yml`). Chacun est devenu le verdict de ses
tranches. Ce test tient ce qui le rendrait faux :

- la répartition (`aides_tranche.repartir`) : chaque test dans une tranche et une seule ;
- le compte (`compte_tranches.compter`) : une tranche absente, un test perdu, joué deux fois
  ou retenu sans être joué, chacun rend rouge ;
- la décision (`compte_tranches.decider`) : hors des trois cas nommés, rien d'autre que
  `success` n'est vert ;
- le câblage : verdict sous `always()`, qui lit CHAQUE job dont il dépend, et des tranches
  numérotées de 1 à N.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from tests.aides_compose import RACINE, lire_yaml
from tests.aides_tranche import COUTS, fichier_de, poids_des_fichiers, repartir, tranche_de

sys.path.insert(0, str(RACINE / "scripts" / "ci"))
import compte_tranches as ct  # noqa: E402
import durees_tranches as dt  # noqa: E402

WORKFLOWS = RACINE / ".github" / "workflows"
#: workflow → (job au nom requis, job des tranches)
SUITES = {
    "ci.yml": ("pytest-verdict", "pytest-tranches"),
    "postgresql.yml": ("mesure", "tranches"),
}
SUITE = [f"tests/test_{f}.py::test_{n}" for f in "abcdefg" for n in range(ord(f) - 95)]


def releves(sur: int = 3) -> tuple[list[dict], list[dict]]:
    places = repartir(SUITE, sur, {})
    parts = {r: [t for t in SUITE if places[fichier_de(t)] == r] for r in range(1, sur + 1)}
    return (
        [{"rang": r, "sur": sur, "suite": list(SUITE), "retenus": p} for r, p in parts.items()],
        [
            {"rang": r, "sur": sur, "joues": list(p), "durees": {fichier_de(t): 2.0 for t in p}}
            for r, p in parts.items()
        ],
    )


# ── Répartir ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sur", [1, 2, 5])
def test_chaque_test_va_dans_une_tranche_et_une_seule(sur):
    places = repartir(SUITE, sur, {})
    assert set(places) == {fichier_de(t) for t in SUITE}
    assert set(places.values()) == set(range(1, sur + 1))
    assert repartir(SUITE[::-1], sur, {}) == places, "la répartition dépend de l'ordre"
    charges = [sum(places[fichier_de(t)] == r for t in SUITE) for r in range(1, sur + 1)]
    assert max(charges) - min(charges) <= max(ord(f) - 95 for f in "abcdefg")


def test_un_fichier_pese_sa_duree_pas_son_nombre_de_tests():
    """La faute d'origine : dix tests lents rangés comme dix tests purs."""
    suite = [f"tests/test_{f}.py::test_{n}" for f in ("lent1", "lent2") for n in range(10)]
    suite += [f"tests/test_{f}.py::test_{n}" for f in ("pur1", "pur2") for n in range(20)]
    couts = {f"tests/test_{f}.py": c for f, c in (("lent1", 1500), ("lent2", 1500))}
    couts |= {f"tests/test_{f}.py": 10 for f in ("pur1", "pur2")}
    places = repartir(suite, 2, couts)
    assert places["tests/test_lent1.py"] != places["tests/test_lent2.py"]
    #  Un fichier neuf pèse la moyenne des connus : jamais rien, jamais tout.
    neuf = ["tests/test_neuf.py::test_1"]
    assert poids_des_fichiers(neuf, couts) == {"tests/test_neuf.py": 755}
    assert poids_des_fichiers(neuf, {}) == {"tests/test_neuf.py": 1}


def test_les_couts_livres_sont_des_millisecondes_par_fichier_de_tests():
    livres = json.loads(COUTS.read_text(encoding="utf-8"))
    assert len(livres) > 400, "relevé partiel : la répartition retomberait sur la moyenne"
    assert all(f.startswith("tests/") and f.endswith(".py") for f in livres)
    assert all(isinstance(c, int) and c >= 1 for c in livres.values())
    assert dt.COUTS == COUTS, "le script n'écrit pas ce que le greffon lit"


def _releves_minutes(vitesses: list[float], vrai: dict[str, float] | None = None):
    """Douze fichiers par tranche, prévus à 10 s, joués sur des machines inégales."""
    collectes, joues = [], []
    suite = [f"tests/test_{r}_{n}.py::test_1" for r in range(len(vitesses)) for n in range(12)]
    for rang, v in enumerate(vitesses, 1):
        siens = [t for t in suite if t.startswith(f"tests/test_{rang - 1}_")]
        commun = {"rang": rang, "sur": len(vitesses)}
        prevues = {fichier_de(t): 10.0 for t in siens}
        durees = {f: v * (vrai or {}).get(f, 10.0) for f in prevues}
        collectes.append({**commun, "suite": suite, "retenus": siens})
        joues.append({**commun, "joues": siens, "durees": durees, "prevues": prevues})
    return collectes, joues


def test_les_couts_se_tirent_des_releves_et_un_releve_faux_n_ecrit_rien(tmp_path, monkeypatch):
    cible = tmp_path / "couts.json"
    monkeypatch.setattr(dt, "COUTS", cible)
    monkeypatch.setattr(sys, "argv", ["durees_tranches.py", "--dossier", str(tmp_path / "r")])
    assert dt.main() == 2 and not cible.exists(), "aucun relevé : rien ne s'écrit"
    #  La machine de la tranche 2 est deux fois plus lente ; un seul fichier coûte vraiment plus.
    collectes, joues = _releves_minutes([1.0, 2.0, 1.0], {"tests/test_1_3.py": 30.0})
    for nom, liste in (("collecte", collectes), ("joues", joues)):
        for r in liste:
            #  Un dossier par tranche : la forme que rend `gh run download`.
            dossier = tmp_path / "r" / f"tranche-pytest-{r['rang']}"
            dossier.mkdir(parents=True, exist_ok=True)
            (dossier / f"{nom}-{r['rang']}.json").write_text(json.dumps(r), encoding="utf-8")
    assert dt.main() == 0
    ecrits = json.loads(cible.read_text(encoding="utf-8"))
    assert ecrits.pop("tests/test_1_3.py") == 30000
    assert set(ecrits.values()) == {10000}, "la lenteur d'une machine est entrée dans les coûts"
    cible.unlink()
    (tmp_path / "r" / "tranche-pytest-2" / "joues-2.json").unlink()
    assert dt.main() == 2 and not cible.exists(), "une tranche manque : rien ne s'écrit"


def test_un_desequilibre_se_dit_sans_rougir_et_une_machine_lente_n_en_est_pas_un():
    lente = ct.equilibre(_releves_minutes([1.0, 1.9])[1])
    assert "chargée : 0 %" in lente and "1.9 fois" in lente and "refaire" not in lente
    lourds = {f"tests/test_0_{n}.py": 40.0 for n in range(5)}
    lourde = ct.equilibre(_releves_minutes([1.0, 1.0], lourds)[1])
    assert "38 %" in lourde and "durees_tranches.py" in lourde
    for illisible in ([], [{}], [{"durees": {"a": 9.0}, "prevues": {"a": 9.0}}]):
        assert "INCONNU" in ct.equilibre(illisible)


@pytest.mark.parametrize("texte", ["", "2", "0/5", "6/5", "a/b", "1/5/2", "-1/5"])
def test_une_tranche_illisible_est_refusee(texte):
    with pytest.raises(ValueError):
        tranche_de(texte)
    assert tranche_de("2/5") == (2, 5)


# ── Compter ─────────────────────────────────────────────────────────────────


def test_les_tranches_additionnees_font_la_suite():
    assert ct.compter(*releves()) == []


def _sans_une_tranche(c, j):
    del c[1], j[1]


def _tranche_non_jouee(c, j):
    del j[2]


def _test_perdu(c, j):
    j[0]["joues"].remove(c[0]["retenus"].pop())


def _test_retenu_mais_pas_joue(c, j):
    j[0]["joues"].pop()


def _test_joue_deux_fois(c, j):
    c[0]["retenus"].append(c[1]["retenus"][0])
    j[0]["joues"].append(j[1]["joues"][0])


def _suites_differentes(c, j):
    c[1]["suite"].append("tests/test_z.py::test_1")


def _rang_en_double(c, j):
    c[1]["rang"] = j[1]["rang"] = 1


def _suite_vide(c, j):
    for r in c:
        r["suite"], r["retenus"] = [], []
    for r in j:
        r["joues"] = []


@pytest.mark.parametrize(
    "abimer",
    [
        _sans_une_tranche,
        _tranche_non_jouee,
        _test_perdu,
        _test_retenu_mais_pas_joue,
        _test_joue_deux_fois,
        _suites_differentes,
        _rang_en_double,
        _suite_vide,
    ],
)
def test_un_compte_faux_est_rouge(abimer):
    collectes, joues = releves()
    abimer(collectes, joues)
    assert ct.compter(collectes, joues)


def test_sans_releve_ou_releve_illisible_le_verdict_est_rouge(tmp_path, capsys):
    assert ct.compter([], []) and ct.main(["compter", str(tmp_path)]) == 1
    (tmp_path / "collecte-1.json").write_text("{", encoding="utf-8")
    assert ct.main(["compter", str(tmp_path)]) == 1
    assert "illisible" in capsys.readouterr().out


# ── Décider ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("resultats", "attendu"),
    [
        #  contrôles, tranches, suite due, déjà vert
        (("success", "success", "true", ""), "compter"),
        (("success", "skipped", "false", ""), "vert"),
        (("skipped", "skipped", "true", "oui"), "vert"),
        (("success", "failure", "true", ""), "rouge"),
        (("success", "cancelled", "true", ""), "rouge"),
        (("success", "skipped", "true", ""), "rouge"),
        (("success", "skipped", "", ""), "rouge"),
        (("success", "", "false", ""), "rouge"),
        (("failure", "success", "true", ""), "rouge"),
        (("skipped", "skipped", "false", ""), "rouge"),
        (("failure", "skipped", "true", "oui"), "rouge"),
        #  Jouée par le lot à la version près (#4215) : seul le saut des tranches s'excuse.
        (("success", "skipped", "true", "lot"), "vert"),
        (("failure", "skipped", "true", "lot"), "rouge"),
        (("skipped", "skipped", "true", "lot"), "rouge"),
        (("success", "cancelled", "true", "lot"), "rouge"),
        (("success", "failure", "true", "lot"), "rouge"),
        (("", "", "", ""), "rouge"),
        #  La nuit, à l'heure avancée (#4464) : due même sur l'arbre déjà jugé, jamais sautée.
        (("skipped", "success", "nuit", "oui"), "compter"),
        (("success", "success", "nuit", ""), "compter"),
        (("skipped", "skipped", "nuit", "oui"), "rouge"),
        (("success", "skipped", "nuit", "lot"), "rouge"),
        (("skipped", "failure", "nuit", "oui"), "rouge"),
        (("failure", "success", "nuit", "oui"), "rouge"),
        (("skipped", "success", "nuit", ""), "rouge"),
    ],
)
def test_seul_un_vert_nomme_est_vert(resultats, attendu):
    vert, raison = ct.decider(*resultats)
    assert attendu == ("compter" if vert and raison == "compter" else "vert" if vert else "rouge")


# ── Le câblage ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("fichier", SUITES)
def test_le_job_requis_juge_toutes_ses_tranches(fichier):
    jobs = lire_yaml(WORKFLOWS / fichier)["jobs"]
    verdict, tranches = jobs[SUITES[fichier][0]], jobs[SUITES[fichier][1]]
    assert verdict["if"] == "always()", "sauté, GitHub le compterait comme un succès"
    (juge,) = [e for e in verdict["steps"] if e.get("uses") == "./.github/actions/verdict-pytest"]
    assert "if" not in juge and "continue-on-error" not in juge
    besoins = verdict["needs"] if isinstance(verdict["needs"], list) else [verdict["needs"]]
    #  `arbre` et `lot` ne jugent rien : en échec, ils ne prouvent rien et tout joue.
    for besoin in set(besoins) - {"arbre", "lot"}:
        assert f"${{{{ needs.{besoin}.result }}}}" in juge["with"].values(), besoin
    assert "continue-on-error" not in tranches
    assert tranches["strategy"]["fail-fast"] is False
    rangs = tranches["strategy"]["matrix"]["tranche"]
    assert rangs == list(range(1, len(rangs) + 1)) and len(rangs) > 1
    env = tranches["env"]
    assert env["PYTEST_TRANCHE"] == "${{ matrix.tranche }}/${{ strategy.job-total }}"
    (releve,) = [e for e in tranches["steps"] if "upload-artifact" in str(e.get("uses"))]
    assert releve["with"]["path"] == env["RAPPORT_TRANCHE"]
    assert releve["with"]["if-no-files-found"] == "error" and "if" not in releve


def test_l_action_joue_les_deux_temps_du_verdict():
    etapes = lire_yaml(RACINE / ".github/actions/verdict-pytest/action.yml")["runs"]["steps"]
    assert "decider" in etapes[0]["run"] and "if" not in etapes[0]
    for cle in ("TRANCHES", "CONTROLES", "SUITE_DUE", "DEJA_VERT"):
        assert cle in etapes[0]["env"]
    motif = etapes[1]["with"]["pattern"]
    assert "compter" in etapes[-1]["run"] and etapes[1]["with"]["path"] in etapes[-1]["run"]
    for fichier, (_, tranches) in SUITES.items():
        job = lire_yaml(WORKFLOWS / fichier)["jobs"][tranches]
        noms = [e["with"]["name"] for e in job["steps"] if "upload-artifact" in str(e.get("uses"))]
        assert noms == [motif.replace("*", "${{ matrix.tranche }}")]


# ── Le greffon, dans un vrai pytest ─────────────────────────────────────────


def test_deux_tranches_jouees_par_pytest_font_la_suite(tmp_path):
    """Le chemin entier, workers compris : la sélection `-m` passe avant la tranche."""
    essai = tmp_path / "essai"
    essai.mkdir()
    (essai / "pytest.ini").write_text("[pytest]\nmarkers = ecarte: hors de la suite\n")
    for nom, nombre in (("a", 3), ("b", 2), ("c", 1)):
        lignes = [
            "from pytest import mark",
            f"@mark.parametrize('n', range({nombre}))",
            "def test_n(n): pass",
            "@mark.ecarte",
            "def test_ecarte(): pass",
        ]
        (essai / f"test_{nom}.py").write_text("\n".join(lignes))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "TESTS_"))}
    env |= {"RAPPORT_TRANCHE": str(tmp_path / "releve"), "PYTHONPATH": str(RACINE / "api")}
    commande = [sys.executable, "-m", "pytest", "-q", "-n", "2", "-p", "no:cacheprovider"]
    commande += ["-p", "tests.aides_tranche", "-m", "not ecarte"]
    for rang in (1, 2):
        env["PYTEST_TRANCHE"] = f"{rang}/2"
        r = subprocess.run(commande, cwd=essai, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "skipped" not in r.stdout
    assert ct.main(["compter", str(tmp_path / "releve")]) == 0
    collecte = json.loads((tmp_path / "releve" / "collecte-1.json").read_text(encoding="utf-8"))
    assert len(collecte["suite"]) == 6
    joues = json.loads((tmp_path / "releve" / "joues-1.json").read_text(encoding="utf-8"))
    assert set(joues["durees"]) == {fichier_de(t) for t in joues["joues"]}
    assert set(joues["prevues"]) == set(joues["durees"]) and all(joues["prevues"].values())
    env["PYTEST_TRANCHE"] = "3/2"
    r = subprocess.run(commande, cwd=essai, env=env, capture_output=True, text=True)
    assert r.returncode == 4, "une tranche impossible doit refuser, jamais jouer autre chose"

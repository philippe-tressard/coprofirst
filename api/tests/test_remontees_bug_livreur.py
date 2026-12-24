"""La livraison d'un correctif du robot, palier 3 : ce que le script MESURE et ÉCRIT, la garde
rejouée avant chaque fusion, les secrets et l'extinction du workflow (#3735)."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
from types import SimpleNamespace

import httpx
import pytest
import yaml

from app.utils.remontees_bug import correctif as cf
from app.utils.remontees_bug import livraison as lv
from app.utils.remontees_bug import tri
from tests.aides_livraison import (
    AUTRE_TETE,
    ROBOT,
    T0,
    TETE,
    commentaire,
    geste,
    pr_du_robot,
    situation,
)
from tests.aides_remontees_bug import appels_print, importer_script

RACINE = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = RACINE / "infra" / "signalements" / "livrer-signalements.yml"
SCRIPT = RACINE / "api" / "scripts" / "livrer_signalement.py"
CONDUCTEUR = RACINE / "scripts" / "poste" / "conduire-mep.sh"


# ── Le script : ce qu'il mesure, et la garde ────────────────────────────────


@pytest.fixture
def script(monkeypatch):
    return importer_script(monkeypatch, "livrer_signalement")


def test_un_stop_de_la_deuxieme_page_est_lu(script):
    def repondre(requete: httpx.Request) -> httpx.Response:
        page = int(requete.url.params["page"])
        n = script.PAR_PAGE if page == 1 else 1
        mot = "bavardage" if page == 1 else "STOP"
        un = {
            "user": {"login": "editeur"},
            "body": mot,
            "author_association": "OWNER",
            "created_at": "2026-12-20T09:00:00Z",
        }
        return httpx.Response(200, json=[un] * n, request=requete)

    depot = script.DepotLu("x/y", "jeton")
    depot.c = httpx.Client(transport=httpx.MockTransport(repondre))
    lus = depot.echanges(7)
    assert len(lus) == script.PAR_PAGE + 1 and lus[-1].corps == "STOP"
    assert lus[0].cree_le == T0


def test_une_liste_de_controles_tronquee_ne_vaut_pas_tout_est_vert(script):
    logiciel = script.LogicielLu("jeton")
    corps = {"total_count": 2, "check_runs": [{"name": "suite", "conclusion": "success"}]}
    logiciel.c = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=corps, request=r))
    )
    assert geste(situation(controles=logiciel.controles(TETE))) == lv.ATTENDRE


@pytest.mark.parametrize(
    ("mesuree", "code"),
    [
        (situation(), 0),
        (situation(commentaire("STOP", 3)), 1),
        (situation(pr=pr_du_robot(tete=AUTRE_TETE)), 1),
        (situation(pr=pr_du_robot(etat="fusionnée"), dev_en_avance=True), 0),
    ],
)
def test_la_garde_relit_tout_avant_chaque_fusion(script, monkeypatch, mesuree, code):
    monkeypatch.setattr(script, "_acces", lambda: (None, None))
    monkeypatch.setattr(script, "mesurer", lambda *a: mesuree)
    assert script.autoriser(7, TETE) == code


def test_un_seul_correctif_part_par_passage_avec_son_titre_et_ses_sorties(
    script, monkeypatch, tmp_path, capsys
):
    derniere = None
    etiquettes = [{"name": tri.ETIQUETTE_PERMANENTE}, {"name": cf.PROPOSE}]
    ouverts = {7: {"labels": etiquettes}, 8: {"labels": etiquettes}, 9: {"labels": []}}
    etat = {"defaut": "annonce vieille de 40 minutes"}
    depot = SimpleNamespace(
        ouverts=lambda: ouverts,
        derniere_livraison=lambda: derniere,
        etat_du_site=lambda: (None, etat["defaut"]),
    )
    monkeypatch.setattr(script, "_acces", lambda: (depot, None))
    monkeypatch.setattr(script, "mesurer", lambda n, *a: situation())
    monkeypatch.setenv("EDITEUR", "editeur")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "sorties"))
    #  Un site qui n'annonce plus rien : personne ne part, et le passage échoue pour le dire.
    assert script.decider(None, tmp_path / "travail", ecrire=False) == 1
    assert "vieille de 40 minutes" in capsys.readouterr().out
    assert not (tmp_path / "sorties").exists()
    etat["defaut"] = ""
    assert script.decider(None, tmp_path / "travail", ecrire=False) == 0
    assert "#8 : attendre — un autre correctif part à ce passage" in capsys.readouterr().out
    sorties = (tmp_path / "sorties").read_text(encoding="utf-8")
    assert sorties == f"numero=7\npr=9\ntete={TETE}\n"
    assert (tmp_path / "travail" / "titre.txt").read_text(encoding="utf-8").startswith("fix: ")
    assert "INCONNU" in (tmp_path / "travail" / "corps.md").read_text(encoding="utf-8")
    derniere = script.horloge.maintenant()
    script.decider(None, tmp_path / "travail", ecrire=False)
    assert "#7 : attendre — une livraison par jour au plus" in capsys.readouterr().out
    assert (tmp_path / "sorties").read_text(encoding="utf-8") == sorties


def test_ce_que_le_robot_charge_ne_se_livre_pas_par_le_robot():
    """Le livreur tourne avec un jeton d'écriture : un correctif parti sans relecture humaine
    ne doit pas y exécuter son propre code. Les imports se LISENT, jamais une liste."""
    code = (
        "import sys; sys.path[:0] = ['scripts', '.']\n"
        "import livrer_signalement, corriger_signalement, trier_signalement\n"
        "print('\\n'.join(getattr(m, '__file__', None) or '' for m in list(sys.modules.values())))"
    )
    api = RACINE / "api"
    vus = subprocess.run(
        [sys.executable, "-c", code], cwd=api, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    charges = [
        pathlib.Path(v).resolve().relative_to(RACINE).as_posix()
        for v in vus
        if v and pathlib.Path(v).resolve().is_relative_to(api) and "site-packages" not in v
    ]
    assert len(charges) > 20, "aucun import relevé : la mesure est cassée"
    livrables = [
        c for c in charges if cf.classer([cf.Fichier(chemin=c, ajoutees=["a"])])[0] != cf.SENSIBLE
    ]
    assert livrables == [], "à ajouter à `correctif._SENSIBLES`"


def test_ce_que_le_conducteur_execute_ne_se_livre_pas_par_le_robot():
    """Même règle pour les scripts : tout fichier que le conducteur et le pré-check sans nœud
    sourcent ou lancent, de proche en proche, est sensible. Les chemins se LISENT."""
    #  Ce qu'un script source ou lance ; ce qu'un module importe. Un chemin seulement CITÉ
    #  (l'exemple d'un autotest, une table de règles) est une donnée.
    lance = re.compile(r"""(?:^|[\s;(])(?:\.|bash|node|python3?) +"?([$\w./-]+\.(?:sh|mjs|py))\b""")
    importe = re.compile(r"""\bfrom '(\.[\w./-]+\.mjs)'""")
    vus, a_lire = set(), [CONDUCTEUR, RACINE / "scripts" / "poste" / "precheck-sans-noeud.sh"]
    while a_lire:
        fichier = a_lire.pop()
        if fichier in vus:
            continue
        vus.add(fichier)
        motif = lance if fichier.suffix == ".sh" else importe
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            if ligne.lstrip().startswith(("#", "//", "*")):
                continue
            for cite in motif.findall(ligne):
                nom = cite.removeprefix("$RACINE_DEPOT/")
                for candidat in (RACINE / nom, fichier.parent / nom):
                    if candidat.is_file():
                        a_lire.append(candidat.resolve())
    charges = {f.relative_to(RACINE).as_posix() for f in vus}
    assert {
        "scripts/lib/lib-precheck-post.sh",
        "scripts/lib/lib-mep-dev.sh",
        "scripts/lib/lib-ssh-poste.sh",
        "scripts/poste/reprendre-dependabot.py",
        "front/scripts/check-regles-partagees.mjs",
    } <= charges, "le relevé ne suit plus les scripts"
    livrables = [
        c for c in charges if cf.classer([cf.Fichier(chemin=c, ajoutees=["a"])])[0] != cf.SENSIBLE
    ]
    assert livrables == [], "à ajouter à `correctif._SENSIBLES`"


def test_le_script_ne_fusionne_ni_ne_pousse(script):
    """Un seul conducteur de MEP : fusionner et pousser sont ses gestes, gardés par lui."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "/merge" not in source and ".pousser(" not in source and "ouvrir_pr" not in source


def test_le_journal_ne_porte_aucun_texte():
    appels = appels_print(SCRIPT)
    assert len(appels) >= 5
    for appel in appels:
        assert not re.search(r"title|body|corps|commentaires", appel), appel


def test_un_ticket_livre_est_ferme_comme_termine_et_etiquete(script):
    """Au niveau HTTP : ce que GitHub reçoit, pas ce que le plan annonce."""
    recus = []

    def repondre(requete: httpx.Request) -> httpx.Response:
        recus.append((requete.method, requete.url.path, json.loads(requete.content)))
        return httpx.Response(200, json={}, request=requete)

    s = situation(dans_main=True, version_main="4.34.0", version_servie="4.34.0")
    depot = script.DepotLu("x/y", "jeton")
    depot.c = httpx.Client(transport=httpx.MockTransport(repondre))
    depot.jouer(7, lv.planifier(s, lv.decider(s, T0), "editeur", T0))
    assert "@editeur" in recus[0][2]["body"] and "4.34.0" in recus[0][2]["body"]
    assert recus[-2][2] == {"labels": [lv.DEPLOYE]}
    assert recus[-1][0] == "PATCH"
    assert recus[-1][2] == {"state": "closed", "state_reason": "completed"}


def test_l_etat_de_fusion_se_relit_tant_que_github_le_calcule(script, monkeypatch):
    monkeypatch.setattr(script.time, "sleep", lambda s: None)
    lectures = {"n": 0}
    pr = {
        "state": "open",
        "merged": False,
        "user": {"login": ROBOT},
        "head": {"ref": "robot/signalement-7", "sha": TETE, "repo": None},
        "base": {"ref": "dev"},
        "html_url": "https://exemple.test/pr/9",
        "changed_files": 0,
        "created_at": "2026-12-20T09:00:00Z",
    }

    def repondre(requete: httpx.Request) -> httpx.Response:
        if requete.url.path.endswith("/pulls"):
            return httpx.Response(200, json=[{"number": 9}], request=requete)
        if requete.url.path.endswith("/commits"):
            return httpx.Response(200, json=[], request=requete)
        if "diff" in requete.headers["accept"]:
            return httpx.Response(200, text="", request=requete)
        lectures["n"] += 1
        etat = "unknown" if lectures["n"] < 3 else "clean"
        return httpx.Response(200, json={**pr, "mergeable_state": etat}, request=requete)

    logiciel = script.LogicielLu("jeton")
    logiciel.c = httpx.Client(transport=httpx.MockTransport(repondre))
    lue = logiciel.pr_du_signalement(7)
    assert lue.fusion == "clean" and not lue.du_depot


# ── Le workflow ─────────────────────────────────────────────────────────────


def _job() -> dict:
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    assert set(jobs) == {"livrer"}
    return jobs["livrer"]


def _etape(nom: str) -> dict:
    return next(e for e in _job()["steps"] if e.get("name") == nom)


def test_eteint_tant_que_l_editeur_n_a_pas_donne_son_troisieme_accord():
    job = _job()
    assert "vars.LIVRAISON_ACTIVE == 'true' &&" in job["if"]
    assert job["env"]["ECRIRE"] == (
        "${{ vars.LIVRAISON_ACTIVE == 'true' && inputs.a_blanc != true }}"
    )
    jeton = next(e for e in job["steps"] if e.get("id") == "jeton-logiciel")
    assert "vars.LIVRAISON_ACTIVE == 'true' && inputs.a_blanc != true" in jeton["if"]
    assert '[ "$ECRIRE" = "true" ] || args+=(--a-blanc)' in _etape("Mettre en production")["run"]


def test_seul_l_editeur_reveille_le_robot_par_un_commentaire():
    assert "github.event.sender.login == github.repository_owner" in _job()["if"]


def test_ce_qui_ecrit_fait_tourner_main():
    branche = _etape("Cloner le logiciel")["env"]["BRANCHE"]
    assert branche == "${{ env.ECRIRE != 'true' && inputs.branche || 'main' }}"


def test_le_job_n_a_ni_agent_ni_cle_anthropic_et_ses_jetons_sont_bornes():
    texte = json.dumps(_job(), ensure_ascii=False)
    assert set(re.findall(r"secrets\.(\w+)", texte)) == {"TRI_APP_CLE"}
    assert "claude" not in texte.lower().replace("anthropic", "")
    droits = {
        e["id"]: {k for k in e["with"] if k.startswith("permission-")}
        for e in _job()["steps"]
        if "create-github-app-token" in e.get("uses", "")
    }
    assert droits == {
        "jeton": {"permission-issues"},
        "jeton-logiciel": {"permission-contents", "permission-pull-requests"},
        "jeton-compte-rendu": {"permission-issues"},
    }
    for etape in _job()["steps"]:
        if "uses" in etape:
            assert re.search(r"@[0-9a-f]{40}\b", etape["uses"]), etape["uses"]


def test_la_mise_en_production_passe_par_le_conducteur_sous_garde():
    run = _etape("Mettre en production")["run"]
    assert "scripts/poste/conduire-mep.sh" in run
    assert "--sans-noeud" in run and "--garde" in run and "autoriser" in run
    #  L'attente du déploiement dépasse l'heure du jeton de l'App : l'annonce du site se lit
    #  avec celui d'Actions, qui vit autant que le job et ne sait que lire les tickets.
    assert '--etat "$etat"' in run and 'GH_TOKEN="$JETON_ETAT"' in run
    assert _etape("Mettre en production")["env"]["JETON_ETAT"] == "${{ github.token }}"
    assert _job()["permissions"] == {"issues": "read"}
    assert "gh pr merge" not in run


def test_la_garde_fige_le_ticket_et_le_commit_juges(tmp_path):
    """Le conducteur pose ses propres variables : la garde lue par nom recevait la tête de
    `dev`, et retenait toute fusion vers `main`. On joue la garde que le workflow écrit."""
    run = _etape("Mettre en production")["run"]
    bloc = run[run.index("garde=") : run.index("args=(")]
    trace = tmp_path / "trace"
    (tmp_path / "logiciel" / "api").mkdir(parents=True)
    faux = tmp_path / "python"
    faux.write_text(f'#!/bin/sh\necho "$@" > {trace}\n', encoding="utf-8")
    faux.chmod(0o755)
    env = {
        "PATH": f"{tmp_path}:/usr/bin:/bin",
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_WORKSPACE": str(tmp_path),
        "JETON_TICKETS": "x",
        "NUMERO": "7",
        "TETE": TETE,
    }
    suite = f'{bloc}\nTETE={AUTRE_TETE}; NUMERO=8; bash "$garde"'
    subprocess.run(["bash", "-euo", "pipefail", "-c", suite], env=env, check=True)
    assert trace.read_text().split()[1:] == ["autoriser", "--numero", "7", "--tete", TETE]


def test_le_conducteur_rejoue_la_garde_et_lie_la_fusion_au_commit_juge():
    source = CONDUCTEUR.read_text(encoding="utf-8")
    fusion = source[source.index("\nfusionner() {") :]
    fusion = fusion[: fusion.index("\n}\n")]
    assert fusion.index("garder ") < fusion.index("pr merge")
    assert '--match-head-commit "$TETE_JUGEE"' in fusion
    assert source.count("pr merge ") == 1, "une seule fusion dans le conducteur"


def test_sans_l_option_le_conducteur_ne_change_pas():
    """Au poste, les gestes ajoutés pour le robot ne lisent rien, ne lient rien, ne retiennent
    rien : les fonctions du script sont jouées avec des commandes qui échoueraient."""
    source = CONDUCTEUR.read_text(encoding="utf-8")
    fonctions = "".join(
        source[(i := source.index(f"\n{nom}() {{")) : source.index("\n}\n", i) + 3]
        for nom in ("exiger_seul", "garder", "exiger_precheck")
    )
    essai = (
        'SANS_NOEUD=""; GARDE=""; TETE_JUGEE=""; SHA_LOT=""; A_BLANC=""; LOT=7; AUTEUR_LOT=""\n'
        'for c in g git timeout reporter bash; do eval "$c() { echo APPEL $c; exit 9; }"; done\n'
        f"{fonctions}\n"
        'exiger_seul ""; garder 7; echo "options: ${TETE_JUGEE:+--match-head-commit}"'
    )
    joue = subprocess.run(["bash", "-uc", essai], capture_output=True, text=True, check=False)
    assert (joue.returncode, joue.stdout) == (0, "options: \n"), joue.stderr
    for ligne in source.splitlines():
        if "precheck-sans-noeud.sh" in ligne and not ligne.startswith("#"):
            assert ligne.startswith("    "), "hors d'un bloc réservé à --sans-noeud"


def test_aucune_expression_ne_s_interpole_dans_un_script():
    """Une valeur passe par `env:`, jamais par le texte du script."""
    for etape in _job()["steps"]:
        assert "${{" not in etape.get("run", ""), etape.get("name")

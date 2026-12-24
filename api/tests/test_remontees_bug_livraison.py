"""La livraison d'un correctif du robot, palier 3 (spec `remontee-bugs.md` §5, #3735).

Le robot met en production sans relecture humaine : ces tests tiennent ce qui l'en empêche —
la voix de l'éditeur, la retenue, la PR rejugée, les contrôles exigés — et les secrets du
job. Le conducteur a ses autotests (`lib-mep-sans-noeud.sh --selftest`).
"""

from __future__ import annotations

import json
import pathlib
import re
from datetime import datetime, timedelta

import httpx
import pytest
import yaml

from app.utils.remontees_bug import contrat, tri
from app.utils.remontees_bug import correctif as cf
from app.utils.remontees_bug import livraison as lv
from tests.aides_remontees_bug import appels_print, importer_script

RACINE = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = RACINE / "infra" / "signalements" / "livrer-signalements.yml"
SCRIPT = RACINE / "api" / "scripts" / "livrer_signalement.py"
CONDUCTEUR = RACINE / "scripts" / "poste" / "conduire-mep.sh"

T0 = datetime(2026, 12, 20, 9, 0)
TETE, AUTRE_TETE = "a" * 40, "b" * 40
ROBOT = contrat.ROBOT_DE_TRI
TEST = cf.Fichier(chemin="api/tests/test_x.py", ajoutees=["def test_x(): ..."], nature="cree")
CODE = cf.Fichier(chemin="api/app/utils/x.py", ajoutees=["a = 2"], retirees=["a = 1"])
ECRAN = cf.Fichier(chemin="front/src/routes/x.svelte", ajoutees=["<b/>"], retirees=["<i/>"])


def _c(corps: str, minutes: int, auteur: str = "editeur", association: str = "OWNER"):
    if auteur != "editeur":
        association = "NONE"
    return lv.Commentaire(
        auteur=auteur, corps=corps, association=association, cree_le=T0 + timedelta(minutes=minutes)
    )


CORRECTIF = _c(cf.ENTETE_CORRECTIF + "\n\nPR ouverte", 0, ROBOT)


def _pr(**champs) -> lv.Pr:
    fichiers = champs.pop("fichiers", [CODE, TEST])
    return lv.Pr(
        **{
            "numero": 9,
            "etat": "ouverte",
            "auteur": ROBOT,
            "branche": "robot/signalement-7",
            "du_depot": True,
            "base": "dev",
            "tete": TETE,
            "commits": [ROBOT],
            "adresse": "https://exemple.test/pr/9",
            "fichiers": fichiers,
            "nb_fichiers": len(fichiers),
            "fusion": "clean",
            **champs,
        }
    )


def _s(*commentaires, pr=None, **champs) -> lv.Situation:
    return lv.Situation(
        **{
            "numero": 7,
            "commentaires": [CORRECTIF, *commentaires],
            "pr": pr or _pr(),
            "controles": [lv.Controle(nom="pytest", conclusion="success")],
            "exiges": ["pytest"],
            **champs,
        }
    )


def _geste(situation, minutes: int = 5) -> str:
    return lv.decider(situation, T0 + timedelta(minutes=minutes)).geste


IMPORTANT = _pr(fichiers=[ECRAN, TEST])
ANNONCE = _c(lv.annonce(IMPORTANT, "editeur", T0), 10, ROBOT)
DOUZE_HEURES = 10 + 12 * 60


# ── La voix de l'éditeur ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("corps", "mot"),
    [
        ("OK", lv.OK),
        ("\n  **Ok.**\n\nEnvoyé de mon téléphone", lv.OK),
        ("STOP", lv.STOP),
        ("Stop, j'ai un doute", lv.STOP),
        ("Non", lv.STOP),
        ("Ok mais attends lundi", lv.AUTRE),
        ("C'est ok ?", lv.AUTRE),
        ("Je regarde\n\n> Répondez **STOP** pour l'arrêter, **OK** pour…", lv.AUTRE),
        ("> OK", lv.AUTRE),
        ("", lv.AUTRE),
    ],
)
def test_seule_la_premiere_ligne_compte_et_ok_se_lit_strictement(corps, mot):
    assert lv.lire_mot(corps) == mot


def test_l_annonce_citee_dans_une_reponse_n_est_pas_un_ok():
    """Le courriel de réponse recopie l'annonce, qui porte « OK » et « STOP »."""
    cite = "\n".join(f"> {ligne}" for ligne in ANNONCE.corps.splitlines())
    assert lv.lire_mot(f"D'accord\n\n{cite}") == lv.AUTRE
    assert lv.lire_mot(cite) == lv.AUTRE


@pytest.mark.parametrize(
    "imposteur",
    [
        _c("OK", 20, ROBOT),
        _c("OK", 20, contrat.APP_DES_NOEUDS),
        _c("OK", 20, "passant"),
        _c(contrat.corps_de_reponse("OK"), 20, contrat.APP_DES_NOEUDS),
    ],
)
def test_nul_autre_que_l_editeur_ne_leve_la_retenue(imposteur):
    assert _geste(_s(ANNONCE, imposteur, pr=IMPORTANT), 30) == lv.ATTENDRE


def test_un_stop_l_emporte_sur_un_ok_venu_apres():
    assert _geste(_s(ANNONCE, _c("STOP", 20), _c("OK", 30), pr=IMPORTANT), 40) == lv.ARRETER


def test_un_ok_d_avant_l_annonce_ne_vaut_pas_pour_elle():
    avant = _s(_c("OK", 5), ANNONCE, pr=IMPORTANT)
    assert _geste(avant, 30) == lv.ATTENDRE


def test_toute_autre_reponse_suspend_meme_apres_la_retenue_et_meme_un_correctif_limite():
    doute = _c("Je regarde ce soir", 20)
    assert _geste(_s(ANNONCE, doute, pr=IMPORTANT), DOUZE_HEURES + 60) == lv.ATTENDRE
    assert _geste(_s(doute), 30) == lv.ATTENDRE
    assert _geste(_s(doute, _c("OK", 25)), 30) == lv.LIVRER


# ── La retenue ──────────────────────────────────────────────────────────────


def test_un_correctif_limite_part_sans_attendre():
    assert _geste(_s()) == lv.LIVRER


def test_un_correctif_important_est_annonce_puis_retenu_douze_heures():
    assert _geste(_s(pr=IMPORTANT), 2000) == lv.ANNONCER
    assert _geste(_s(ANNONCE, pr=IMPORTANT), DOUZE_HEURES - 1) == lv.ATTENDRE
    assert _geste(_s(ANNONCE, pr=IMPORTANT), DOUZE_HEURES) == lv.LIVRER
    assert _geste(_s(ANNONCE, _c("OK", 20), pr=IMPORTANT), 21) == lv.LIVRER


def test_l_annonce_nomme_le_commit_et_mentionne_l_editeur():
    assert TETE in ANNONCE.corps and "@editeur" in ANNONCE.corps
    assert "20 décembre 2026 à 22:00" in ANNONCE.corps, "9 h UTC + 12 h, dites à l'heure de Paris"
    change = IMPORTANT.model_copy(update={"tete": AUTRE_TETE})
    assert _geste(_s(ANNONCE, _c("OK", 20), pr=change), 21) == lv.ARRETER


# ── La PR rejugée au moment de partir ───────────────────────────────────────


@pytest.mark.parametrize(
    "ecart",
    [
        {"auteur": "passant"},
        {"du_depot": False},
        {"branche": "robot/signalement-8"},
        {"base": "main"},
        {"commits": [ROBOT, "passant"]},
        {"commits": [ROBOT, ROBOT]},
        {"commits": [""]},
        {"nb_fichiers": 3},
        {"fichiers": []},
        {"fichiers": [cf.Fichier(chemin="api/app/auth/deps.py", ajoutees=["a"]), TEST]},
        {"fichiers": [cf.Fichier(chemin=".github/workflows/ci.yml", ajoutees=["a"]), TEST]},
        {"fichiers": [cf.Fichier(chemin="front/scripts/check-html.mjs", ajoutees=["a"]), TEST]},
        {"fichiers": [cf.Fichier(chemin="api/tests/conftest.py", ajoutees=["a"]), TEST]},
        {"fichiers": [cf.Fichier(chemin="front/.npmrc", ajoutees=["a"], nature="cree"), TEST]},
        {"etat": "fermée"},
        {"fusion": "dirty"},
    ],
)
def test_une_pr_qui_n_est_plus_celle_du_robot_ne_part_pas_meme_avec_un_ok(ecart):
    assert _geste(_s(_c("OK", 2), pr=_pr(**ecart))) == lv.ARRETER


def test_un_test_affaibli_est_annonce_et_retenu():
    affaibli = cf.Fichier(chemin="api/tests/test_y.py", ajoutees=["b"], retirees=["assert x"])
    assert _geste(_s(pr=_pr(fichiers=[CODE, affaibli]))) == lv.ANNONCER


@pytest.mark.parametrize(
    ("controles", "exiges", "geste"),
    [
        ([("pytest", "failure")], ["pytest"], lv.ARRETER),
        ([("pytest", "success"), ("autre", "cancelled")], ["pytest"], lv.ARRETER),
        ([("pytest", "")], ["pytest"], lv.ATTENDRE),
        ([("pytest", "success")], ["pytest", "ruff"], lv.ATTENDRE),
        ([], ["pytest"], lv.ATTENDRE),
        ([("pytest", "success")], [], lv.ATTENDRE),
        ([("pytest", "success"), ("x", "skipped")], ["pytest"], lv.LIVRER),
    ],
)
def test_les_controles_exiges_par_main_sont_tous_verts(controles, exiges, geste):
    lus = [lv.Controle(nom=n, conclusion=c) for n, c in controles]
    assert _geste(_s(controles=lus, exiges=exiges)) == geste


def test_l_etat_de_fusion_inconnu_fait_attendre():
    assert _geste(_s(pr=_pr(fusion="unknown"))) == lv.ATTENDRE


# ── Après la fusion ─────────────────────────────────────────────────────────


def test_une_livraison_interrompue_reprend_puis_s_arrete():
    fusionnee = _pr(etat="fusionnée")
    echec = _c(lv.interruption("editeur", "https://exemple.test/1"), 60, ROBOT)
    assert _geste(_s(pr=fusionnee, dev_en_avance=True)) == lv.LIVRER
    assert _geste(_s(echec, pr=fusionnee, dev_en_avance=True), 90) == lv.LIVRER
    assert _geste(_s(echec, echec, pr=fusionnee, dev_en_avance=True), 90) == lv.ARRETER
    assert _geste(_s(pr=fusionnee)) == lv.ARRETER, "ni dans main, ni en attente dans dev"


def test_un_stop_apres_la_fusion_dans_dev_dit_que_le_correctif_y_est():
    s = _s(_c("STOP", 20), pr=_pr(etat="fusionnée"), dev_en_avance=True)
    d = lv.decider(s, T0)
    assert d.geste == lv.ARRETER and "DÉJÀ dans dev" in d.raison
    doute = _s(_c("Attends", 20), pr=_pr(etat="fusionnée"), dev_en_avance=True)
    assert _geste(doute) == lv.ATTENDRE


def test_la_correction_ne_se_dit_que_servie():
    servi = {"dans_main": True, "version_main": "4.34.0"}
    assert _geste(_s(version_servie="4.33.0", **servi)) == lv.ATTENDRE
    assert _geste(_s(version_servie="", **servi)) == lv.ATTENDRE
    assert _geste(_s(dans_main=True)) == lv.ATTENDRE, "deux versions illisibles ne s'égalent pas"
    s = _s(version_servie="4.34.0", **servi)
    d = lv.decider(s, T0)
    assert d.geste == lv.TERMINER
    plan = lv.planifier(s, d, "editeur", T0)
    dits = [e for c in plan.commentaires if (e := contrat.lire_entrant(c))]
    assert [(e.type, e.version) for e in dits] == [(contrat.CORRECTION, "4.34.0")]
    assert plan.poser == (lv.DEPLOYE,) and plan.clore == "completed"


def test_l_auteur_n_est_pas_prevenu_deux_fois():
    dit = contrat.ecrire_entrant(contrat.Entrant(type=contrat.CORRECTION, version="4.34.0"))
    s = _s(_c(dit, 60, ROBOT), dans_main=True, version_main="4.34.0", version_servie="4.34.0")
    plan = lv.planifier(s, lv.decider(s, T0), "editeur", T0)
    assert plan.commentaires == [] and plan.poser == (lv.DEPLOYE,)


def test_un_correctif_emporte_par_un_train_humain_se_reconnait_a_son_contenu():
    """#3987 : fermée sans fusion, son commit livré par une autre PR."""
    textes = {CODE.chemin: "x = 0\na = 2\n", TEST.chemin: "def test_x(): ...\n"}
    assert lv.contenu_present([CODE, TEST], textes)
    assert not lv.contenu_present([CODE, TEST], {**textes, TEST.chemin: ""})
    assert not lv.contenu_present([CODE, TEST], {CODE.chemin: textes[CODE.chemin]})
    assert not lv.contenu_present([cf.Fichier(chemin="x", retirees=["a"])], {"x": ""})
    ferme = _s(pr=_pr(etat="fermée"), dans_main=True, version_main="1.0.0", version_servie="1.0.0")
    assert _geste(ferme) == lv.TERMINER


# ── Ce qui s'écrit ──────────────────────────────────────────────────────────


def test_les_comptes_rendus_restent_dans_le_ticket_et_ne_portent_rien_du_signalement():
    for corps in (ANNONCE.corps, lv.interruption("editeur", "https://exemple.test/1")):
        assert contrat.lire_entrant(corps) is None and "@editeur" in corps
    d = lv.Decision(geste=lv.ARRETER, raison="un contrôle de la CI est rouge")
    plan = lv.planifier(_s(), d, "editeur", T0)
    assert plan.poser == (cf.LAISSE,) and "@editeur" in plan.commentaires[0]


def test_le_titre_du_train_porte_la_marque_du_conducteur_et_un_rang_de_correctif():
    assert lv.titre_du_train(7).startswith("fix: {version} — ")
    assert "INCONNU" in lv.corps_du_train(7, 9)


def test_seuls_les_correctifs_proposes_attendent_leur_livraison():
    base = [tri.ETIQUETTE_PERMANENTE, cf.PROPOSE]
    assert lv.a_livrer(base)
    assert not lv.a_livrer([cf.PROPOSE])
    assert not lv.a_livrer([*base, cf.LAISSE])
    assert not lv.a_livrer([*base, lv.DEPLOYE])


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
    corps = {"total_count": 2, "check_runs": [{"name": "pytest", "conclusion": "success"}]}
    logiciel.c = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=corps, request=r))
    )
    assert _geste(_s(controles=logiciel.controles(TETE))) == lv.ATTENDRE


@pytest.mark.parametrize(
    ("situation", "code"),
    [
        (_s(), 0),
        (_s(_c("STOP", 3)), 1),
        (_s(pr=_pr(tete=AUTRE_TETE)), 1),
        (_s(pr=_pr(etat="fusionnée"), dev_en_avance=True), 0),
    ],
)
def test_la_garde_relit_tout_avant_chaque_fusion(script, monkeypatch, situation, code):
    monkeypatch.setattr(script, "_acces", lambda: (None, None, ""))
    monkeypatch.setattr(script, "mesurer", lambda *a: situation)
    assert script.autoriser(7, TETE) == code


def test_le_script_ne_fusionne_ni_ne_pousse(script):
    """Un seul conducteur de MEP : fusionner et pousser sont ses gestes, gardés par lui."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "/merge" not in source and ".pousser(" not in source and "ouvrir_pr" not in source


def test_le_journal_ne_porte_aucun_texte():
    appels = appels_print(SCRIPT)
    assert len(appels) >= 5
    for appel in appels:
        assert not re.search(r"title|body|corps|commentaires", appel), appel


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
    assert "gh pr merge" not in run


def test_le_conducteur_rejoue_la_garde_et_lie_la_fusion_au_commit_juge():
    source = CONDUCTEUR.read_text(encoding="utf-8")
    fusion = source[source.index("\nfusionner() {") :]
    fusion = fusion[: fusion.index("\n}\n")]
    assert fusion.index("garder ") < fusion.index("pr merge")
    assert '--match-head-commit "$TETE"' in fusion
    assert source.count("pr merge ") == 1, "une seule fusion dans le conducteur"


def test_aucune_expression_ne_s_interpole_dans_un_script():
    """Une valeur passe par `env:`, jamais par le texte du script."""
    for etape in _job()["steps"]:
        assert "${{" not in etape.get("run", ""), etape.get("name")

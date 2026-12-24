"""La livraison d'un correctif du robot, palier 3 : la DÉCISION (spec `remontee-bugs.md` §5, #3735).

Le robot met en production sans relecture humaine : ces tests tiennent ce qui l'en empêche —
la voix de l'éditeur, la retenue, la PR rejugée, les contrôles exigés. Le script et le
workflow : `test_remontees_bug_livreur.py` ; le conducteur a ses autotests
(`lib-mep-sans-noeud.sh --selftest`).
"""

from __future__ import annotations

import pathlib
from datetime import timedelta

import pytest
import yaml

from app.utils.remontees_bug import contrat, tri
from app.utils.remontees_bug import correctif as cf
from app.utils.remontees_bug import livraison as lv
from tests.aides_livraison import (
    ANNONCE,
    AUTRE_TETE,
    CODE,
    DOUZE_HEURES,
    IMPORTANT,
    ROBOT,
    SUITE,
    T0,
    TEST,
    TETE,
    commentaire,
    geste,
    pr_du_robot,
    situation,
)

RACINE = pathlib.Path(__file__).resolve().parents[2]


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
        commentaire("OK", 20, ROBOT),
        commentaire("OK", 20, contrat.APP_DES_NOEUDS),
        commentaire("OK", 20, "passant"),
        commentaire(contrat.corps_de_reponse("OK"), 20, contrat.APP_DES_NOEUDS),
    ],
)
def test_nul_autre_que_l_editeur_ne_leve_la_retenue(imposteur):
    assert geste(situation(ANNONCE, imposteur, pr=IMPORTANT), 30) == lv.ATTENDRE


def test_un_stop_l_emporte_sur_un_ok_venu_apres():
    assert (
        geste(situation(ANNONCE, commentaire("STOP", 20), commentaire("OK", 30), pr=IMPORTANT), 40)
        == lv.ARRETER
    )


def test_un_ok_d_avant_l_annonce_ne_vaut_pas_pour_elle():
    avant = situation(commentaire("OK", 5), ANNONCE, pr=IMPORTANT)
    assert geste(avant, 30) == lv.ATTENDRE


def test_toute_autre_reponse_suspend_meme_apres_la_retenue_et_meme_un_correctif_limite():
    doute = commentaire("Je regarde ce soir", 20)
    assert geste(situation(ANNONCE, doute, pr=IMPORTANT), DOUZE_HEURES + 60) == lv.ATTENDRE
    assert geste(situation(doute), 30) == lv.ATTENDRE
    assert geste(situation(doute, commentaire("OK", 25)), 30) == lv.LIVRER


# ── La retenue ──────────────────────────────────────────────────────────────


def test_un_correctif_limite_part_sans_attendre():
    assert geste(situation()) == lv.LIVRER


def test_un_correctif_important_est_annonce_puis_retenu_douze_heures():
    assert geste(situation(pr=IMPORTANT), 2000) == lv.ANNONCER
    assert geste(situation(ANNONCE, pr=IMPORTANT), DOUZE_HEURES - 1) == lv.ATTENDRE
    assert geste(situation(ANNONCE, pr=IMPORTANT), DOUZE_HEURES) == lv.LIVRER
    assert geste(situation(ANNONCE, commentaire("OK", 20), pr=IMPORTANT), 21) == lv.LIVRER


def test_l_annonce_nomme_le_commit_et_mentionne_l_editeur():
    assert TETE in ANNONCE.corps and "@editeur" in ANNONCE.corps
    assert "20 décembre 2026 à 22:00" in ANNONCE.corps, "9 h UTC + 12 h, dites à l'heure de Paris"
    change = IMPORTANT.model_copy(update={"tete": AUTRE_TETE})
    assert geste(situation(ANNONCE, commentaire("OK", 20), pr=change), 21) == lv.ARRETER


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
    assert geste(situation(commentaire("OK", 2), pr=pr_du_robot(**ecart))) == lv.ARRETER


@pytest.mark.parametrize(
    "chemin",
    [
        "api/alembic/versions/9999_x.py",
        "front/package.json",
        "front/src/lib/mentions-legales.ts",
        "api/app/contrat/reference.json",
        "front/tables-clients.json",
    ],
)
def test_migration_dependance_texte_juridique_et_contrat_se_livrent_a_la_main(chemin):
    """Une PR s'en propose, mais ni la retenue ni un « OK » ne les fait partir seuls."""
    pr = pr_du_robot(fichiers=[cf.Fichier(chemin=chemin, ajoutees=["a"]), TEST])
    d = lv.decider(situation(ANNONCE, commentaire("OK", 20), pr=pr), T0 + timedelta(days=2))
    assert d.geste == lv.ARRETER and "à livrer par l'éditeur" in d.raison


def test_un_test_affaibli_est_annonce_et_retenu():
    affaibli = cf.Fichier(chemin="api/tests/test_y.py", ajoutees=["b"], retirees=["assert x"])
    assert geste(situation(pr=pr_du_robot(fichiers=[CODE, affaibli]))) == lv.ANNONCER


@pytest.mark.parametrize(
    ("controles", "exiges", "attendu"),
    [
        ([("suite", "failure")], ["suite"], lv.ARRETER),
        ([("suite", "success"), ("autre", "cancelled")], ["suite"], lv.ARRETER),
        ([("suite", "")], ["suite"], lv.ATTENDRE),
        ([("suite", "success")], ["suite", "ruff"], lv.ATTENDRE),
        ([], ["suite"], lv.ATTENDRE),
        ([("suite", "success")], [], lv.ATTENDRE),
        ([("suite", "success"), ("x", "skipped")], ["suite"], lv.LIVRER),
    ],
)
def test_les_controles_exiges_par_main_sont_tous_verts(controles, exiges, attendu):
    lus = [lv.Controle(nom=n, conclusion=c) for n, c in controles]
    assert geste(situation(controles=lus, exiges=exiges)) == attendu


def test_un_controle_qui_ne_vient_jamais_ne_fait_pas_attendre_sans_fin():
    absent = situation(exiges=[SUITE, "jamais joué"])
    assert geste(absent, 23 * 60) == lv.ATTENDRE
    d = lv.decider(absent, T0 + timedelta(hours=25))
    assert d.geste == lv.ARRETER and "jamais joué" in d.raison


def test_les_controles_reserves_a_main_ne_sont_pas_attendus_sur_une_pr_vers_dev():
    """« Suite pytest sur PostgreSQL » ne tourne que sur ce qui vise `main` : exigée ici,
    elle aurait fait attendre toute livraison sans fin."""
    assert geste(situation(exiges=[SUITE, *lv.CONTROLES_DE_MAIN])) == lv.LIVRER
    de_main = set()
    for chemin in (RACINE / ".github" / "workflows").glob("*.yml"):
        lu = yaml.safe_load(chemin.read_text(encoding="utf-8"))
        vise = ((lu.get("on") or lu.get(True) or {}) or {}).get("pull_request") or {}
        if vise.get("branches") == ["main"]:
            de_main |= {j["name"] for j in lu["jobs"].values() if "name" in j}
    assert lv.CONTROLES_DE_MAIN <= de_main


def test_sans_le_commentaire_du_correctif_rien_ne_part():
    """Un « STOP » se compte depuis ce repère : introuvable, il serait ignoré."""
    nu = situation().model_copy(update={"commentaires": [commentaire("STOP", 5)]})
    assert geste(nu) == lv.ARRETER


def test_l_etat_de_fusion_inconnu_fait_attendre():
    assert geste(situation(pr=pr_du_robot(fusion="unknown"))) == lv.ATTENDRE


# ── Après la fusion ─────────────────────────────────────────────────────────


ECHEC = commentaire(lv.interruption("editeur", "https://exemple.test/1"), 60, ROBOT)


def test_une_livraison_interrompue_attend_la_reprise_de_l_editeur():
    en_route = {"pr": pr_du_robot(etat="fusionnée"), "dev_en_avance": True}
    assert geste(situation(**en_route)) == lv.LIVRER
    assert geste(situation(ECHEC, **en_route), 9000) == lv.ATTENDRE
    assert geste(situation(commentaire("OK", 30), ECHEC, **en_route), 9000) == lv.ATTENDRE
    assert geste(situation(ECHEC, commentaire("OK", 70), **en_route), 80) == lv.LIVRER
    assert geste(situation(ECHEC, commentaire("OK", 70), ECHEC, **en_route), 80) == lv.ATTENDRE
    assert geste(situation(ECHEC, commentaire("STOP", 70), **en_route), 80) == lv.ARRETER
    assert geste(situation(pr=pr_du_robot(etat="fusionnée"))) == lv.ARRETER, "ni main, ni dev"


@pytest.mark.parametrize(
    "etat",
    [
        {"pr": None},
        {"pr": pr_du_robot(etat="fermée")},
        {"pr": pr_du_robot(etat="fusionnée")},  # ni dans main, ni dans dev
    ],
)
def test_aucun_arret_automatique_ne_leve_la_suspension(etat):
    """Rendre le ticket à l'éditeur le sortirait de la file, et la suspension avec lui."""
    assert geste(situation(ECHEC, **etat), 9000) == lv.ATTENDRE
    ancien_stop = situation(commentaire("STOP", 30), ECHEC, **etat)
    assert geste(ancien_stop, 9000) == lv.ATTENDRE, "un « STOP » d'avant l'incident"
    assert geste(situation(ECHEC, commentaire("STOP", 70), **etat), 9000) == lv.ARRETER


def test_un_post_check_en_echec_ne_se_dit_pas_corrige():
    """La version est servie, mais le conducteur s'est arrêté : l'éditeur tranche."""
    servi = {"dans_main": True, "version_main": "4.34.0", "version_servie": "4.34.0"}
    assert geste(situation(ECHEC, **servi)) == lv.ATTENDRE
    assert geste(situation(ECHEC, commentaire("OK", 70), **servi)) == lv.TERMINER


def test_un_incident_retient_toutes_les_livraisons():
    sain, en_panne = situation(), situation(ECHEC, numero=3)
    assert lv.suspension([sain], None, T0) == ""
    assert "n° 3" in lv.suspension([sain, en_panne], None, T0)
    pas_servi = situation(dans_main=True, version_main="2.0.0", version_servie="1.0.0")
    assert lv.suspension([sain, pas_servi], None, T0)


def test_une_livraison_par_jour_au_plus():
    assert lv.suspension([], T0, T0 + timedelta(hours=23)) == "une livraison par jour au plus"
    assert lv.suspension([], T0, T0 + timedelta(hours=24)) == ""


def test_un_stop_apres_la_fusion_dans_dev_dit_que_le_correctif_y_est():
    s = situation(commentaire("STOP", 20), pr=pr_du_robot(etat="fusionnée"), dev_en_avance=True)
    d = lv.decider(s, T0)
    assert d.geste == lv.ARRETER and "DÉJÀ dans dev" in d.raison
    doute = situation(
        commentaire("Attends", 20), pr=pr_du_robot(etat="fusionnée"), dev_en_avance=True
    )
    assert geste(doute) == lv.ATTENDRE


def test_la_correction_ne_se_dit_que_servie():
    servi = {"dans_main": True, "version_main": "4.34.0"}
    assert geste(situation(version_servie="4.33.0", **servi)) == lv.ATTENDRE
    assert geste(situation(version_servie="", **servi)) == lv.ATTENDRE
    assert geste(situation(dans_main=True)) == lv.ATTENDRE, (
        "deux versions illisibles ne s'égalent pas"
    )
    s = situation(version_servie="4.34.0", **servi)
    d = lv.decider(s, T0)
    assert d.geste == lv.TERMINER
    plan = lv.planifier(s, d, "editeur", T0)
    dits = [e for c in plan.commentaires if (e := contrat.lire_entrant(c))]
    assert [(e.type, e.version) for e in dits] == [(contrat.CORRECTION, "4.34.0")]
    assert plan.poser == (lv.DEPLOYE,) and plan.clore == "completed"


def test_l_auteur_n_est_pas_prevenu_deux_fois():
    dit = contrat.ecrire_entrant(contrat.Entrant(type=contrat.CORRECTION, version="4.34.0"))
    s = situation(
        commentaire(dit, 60, ROBOT), dans_main=True, version_main="4.34.0", version_servie="4.34.0"
    )
    plan = lv.planifier(s, lv.decider(s, T0), "editeur", T0)
    assert plan.commentaires == [] and plan.poser == (lv.DEPLOYE,)


def test_un_correctif_emporte_par_un_train_humain_se_reconnait_a_son_contenu():
    """#3987 : fermée sans fusion, son commit livré par une autre PR."""
    textes = {CODE.chemin: "x = 0\na = 2\n", TEST.chemin: "def test_x(): ...\n"}
    assert lv.contenu_present([CODE, TEST], textes)
    assert not lv.contenu_present([CODE, TEST], {**textes, TEST.chemin: ""})
    assert not lv.contenu_present([CODE, TEST], {CODE.chemin: textes[CODE.chemin]})
    assert not lv.contenu_present([cf.Fichier(chemin="x", retirees=["a"])], {"x": ""})
    ferme = situation(
        pr=pr_du_robot(etat="fermée"), dans_main=True, version_main="1.0.0", version_servie="1.0.0"
    )
    assert geste(ferme) == lv.TERMINER


# ── Ce qui s'écrit ──────────────────────────────────────────────────────────


def test_les_comptes_rendus_restent_dans_le_ticket_et_ne_portent_rien_du_signalement():
    for corps in (ANNONCE.corps, lv.interruption("editeur", "https://exemple.test/1")):
        assert contrat.lire_entrant(corps) is None and "@editeur" in corps
    d = lv.GesteDeLivraison(geste=lv.ARRETER, raison="un contrôle de la CI est rouge")
    plan = lv.planifier(situation(), d, "editeur", T0)
    assert (plan.poser, plan.retirer) == ((cf.LAISSE,), (cf.PROPOSE,))
    assert "@editeur" in plan.commentaires[0]


def test_le_titre_du_train_porte_la_marque_du_conducteur_et_un_rang_de_correctif():
    assert lv.titre_du_train(7).startswith("fix: {version} — ")
    assert "INCONNU" in lv.corps_du_train(7, 9)


def test_seuls_les_correctifs_proposes_attendent_leur_livraison():
    base = [tri.ETIQUETTE_PERMANENTE, cf.PROPOSE]
    assert lv.a_livrer(base)
    assert not lv.a_livrer([cf.PROPOSE])
    assert not lv.a_livrer([*base, cf.LAISSE])
    assert not lv.a_livrer([*base, lv.DEPLOYE])

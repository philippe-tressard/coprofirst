"""Le robot de livraison ne part que SEUL, et personne ne fusionne `main` la nuit (#4092) :
`conduire-mep.sh`, joué avec de faux `gh` et `git`.

`verdict_train_seul` a son autotest ; ce qui est tenu ici, c'est ce que le conducteur LIT pour le
nourrir. Un conducteur au poste qui attendait la CI de son lot n'était pas lu : son verrou est
local, et sa PR, `UNSTABLE`, échappait au filtre."""

from __future__ import annotations

import functools
import json
import subprocess

import pytest

from tests.aides_livraison import CONDUCTEUR, SANS_NOEUD, fonctions_du_conducteur

LIB = SANS_NOEUD.parent
FONCTIONS = ("attendre_fusionnable", "garder", "fusionner")
LOT = 7
AUTEUR = "app/robot"
#: Les checks que `ci.yml` rend sur toute PR : une CI verte les porte tous.
VERTS = [
    {"name": nom, "status": "COMPLETED", "conclusion": "SUCCESS"}
    for nom in (
        "Lint Python (Ruff)",
        "Tests Python (pytest)",
        "Scripts d'infra (syntaxe + self-tests)",
        "Build SvelteKit",
        "Tests de navigateur (Playwright)",
    )
]
EN_COURS = [*VERTS, {"name": "autre", "status": "IN_PROGRESS", "conclusion": ""}]
ROUGE = [*EN_COURS, {"name": "rouge", "status": "COMPLETED", "conclusion": "FAILURE"}]

#: `gh` rend les PR décrites, par le vrai `jq` : c'est le filtre du conducteur qui est jugé.
FAUX = r"""
. "$LIB/lib-depot.sh"; . "$LIB/lib-mep-attente.sh"; . "$LIB/lib-mep-sans-noeud.sh"; . "$LIB/lib-mep-nuit.sh"
URGENCE="$RAISON"; LOT=7; AUTEUR_LOT=app/robot; DELAI_CHECKS_MIN=1; PAUSE_S=60; SEUIL_SANS_RUN_MIN=5
A_BLANC=""; GARDE=""; TETE_JUGEE=""; PR_MAIN=9; SHA_LOT=aaa
dire() { echo "$*"; }; stop() { echo "STOP $*"; exit 1; }; reporter() { echo "REPORTÉ $*"; exit 3; }
timeout() { shift 3; "$@"; }; consigne() { echo non; }; sleep() { :; }; date() { cat "$HORLOGE"; }
attendre_checks() { echo "$FIN_CI" > "$HORLOGE"; echo "$VERDICT"; }
agir() { shift; "$@"; }; etat_ecrire() { :; }; etat_pr() { cat "$HORLOGE.pr"; }
git() {
  [ "$COMMITS" != illisible ] || [ "$1" != log ] || return 1
  case " $* " in
    *" fetch "*) ;;
    *" rev-parse "*) echo tete ;;
    *" --grep="*) printf '%s' "$BUMPS" ;;
    *" --format=%T "*) echo arbre-de-main ;;
    *" ^livre "*) ;;
    *) printf '%s\n' "$COMMITS" ;;
  esac
}
g() {
  case "$2" in
    merge) echo "FUSION $3"; echo "MERGED main" > "$HORLOGE.pr"; return ;;
    view) echo tete; return ;;
  esac
  local source=$VERS_DEV
  case " $* " in *" --base main "*) source=$VERS_MAIN ;; esac
  [ "$source" != illisible ] || return 1
  jq -r "${@: -1}" <<<"$source"
}
"""


def _pr(numero: int = 12, etat: str = "UNSTABLE", checks=EN_COURS, **champs) -> dict:
    return {
        "number": numero,
        "isDraft": False,
        "isCrossRepository": False,
        "mergeStateStatus": etat,
        "author": {"login": "editeur", "is_bot": False},
        "statusCheckRollup": checks,
        **champs,
    }


@pytest.fixture
def jouer(tmp_path):
    return functools.partial(_jouer, tmp_path / "horloge")


def _jouer(
    horloge,
    geste: str,
    vers_dev=(),
    vers_main=(),
    commits: str = "",
    bumps: str = "",
    verdict: str = "",
    depart: str = "14:00",
    fin_ci: str = "14:15",
    sans_noeud: str = "1",
    raison: str = "",
):
    horloge.write_text(depart)
    horloge.with_name("horloge.pr").write_text("OPEN main")
    env = {
        "HORLOGE": str(horloge),
        "FIN_CI": fin_ci,
        "SANS_NOEUD": sans_noeud,
        "RAISON": raison,
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "LIB": str(LIB),
        "COMMITS": commits,
        "BUMPS": bumps,
        "VERDICT": verdict,
        "VERS_DEV": vers_dev if isinstance(vers_dev, str) else json.dumps(list(vers_dev)),
        "VERS_MAIN": vers_main if isinstance(vers_main, str) else json.dumps(list(vers_main)),
    }
    script = f"{FAUX}{fonctions_du_conducteur(*FONCTIONS)}\n{geste}"
    joue = subprocess.run(
        ["bash", "-uc", script], capture_output=True, text=True, check=False, env=env
    )
    assert not joue.stderr, joue.stderr
    return joue.returncode, joue.stdout


@pytest.mark.parametrize(
    "pr",
    [
        pytest.param(_pr(), id="un conducteur au poste attend la CI de son lot"),
        pytest.param(_pr(etat="BLOCKED"), id="CI en cours, fusion bloquée d'ici là"),
        pytest.param(_pr(etat="CLEAN", checks=VERTS), id="prête"),
        pytest.param(_pr(etat="UNKNOWN", checks=VERTS), id="GitHub calcule encore"),
    ],
)
def test_une_pr_d_une_personne_prete_ou_en_cours_de_ci_passe_avant_le_robot(jouer, pr):
    code, sortie = jouer('exiger_seul ""', vers_dev=[pr])
    assert (code, sortie) == (3, "REPORTÉ PR prête, ou en cours de CI, vers dev : 12\n")


@pytest.mark.parametrize(
    "pr",
    [
        pytest.param(_pr(numero=LOT), id="le lot lui-même"),
        pytest.param(_pr(author={"login": "app/dependabot", "is_bot": True}), id="un robot"),
        pytest.param(_pr(isDraft=True), id="un brouillon"),
        pytest.param(_pr(isCrossRepository=True), id="une copie du dépôt, hors de la file"),
        pytest.param(_pr(checks=ROUGE), id="un rouge : elle ne part pas"),
        pytest.param(_pr(etat="DIRTY"), id="un conflit : elle ne part pas"),
    ],
)
def test_une_pr_qui_ne_part_pas_ne_retient_pas_le_robot(jouer, pr):
    assert jouer('exiger_seul ""; echo SEUL', vers_dev=[pr]) == (0, "SEUL\n")


@pytest.mark.parametrize(
    "lu",
    [
        {"vers_main": [{"author": {"login": "editeur"}}]},
        {"vers_main": "illisible"},
        {"vers_dev": "illisible"},
        {"commits": "ccc feat: y (#2)"},
        {"commits": "illisible"},
    ],
    ids=[
        "PR vers main d'un autre",
        "PR vers main illisible",
        "PR illisibles",
        "dev occupée",
        "dev illisible",
    ],
)
def test_un_autre_train_ou_une_lecture_manquee_reporte(jouer, lu):
    assert jouer('exiger_seul ""', **lu)[0] == 3


@pytest.mark.parametrize(
    ("arbre", "attendu"), [("arbre-de-main", (0, "SEUL\n")), ("autre", (3, None))]
)
def test_un_lot_deja_livre_ramene_par_une_fusion_n_occupe_pas_dev(jouer, arbre, attendu):
    """La plage est celle du train (#4064) : ce que `main` a déjà reçu n'est le travail de
    personne. Nue, le robot reporterait à chaque passage. Le bump à l'arbre inconnu de `main`,
    lui, reste compté."""
    code, sortie = jouer(
        'exiger_seul ""; echo SEUL', commits="ccc feat: livré (#2)", bumps=f"livre {arbre}"
    )
    assert code == attendu[0] and sortie == (attendu[1] or sortie)


@pytest.mark.parametrize("verdict", ["DELAI", "STOP 1 check(s) rouge(s)"])
def test_un_train_rejoint_pendant_l_attente_se_reporte_sans_passer_pour_une_panne(jouer, verdict):
    """Un code 1 suspend toute livraison jusqu'à l'éditeur ; un code 3 repasse au tour suivant."""
    sa_pr = [{"author": {"login": AUTEUR}}]
    attente = "attendre_fusionnable 9"
    rejoint = "ccc feat: y (#2)\naaa fix: x (#1)"
    code, sortie = jouer(attente, vers_main=sa_pr, commits=rejoint, verdict=verdict)
    assert (code, sortie) == (3, "REPORTÉ dev porte autre chose que ce lot\n")
    code, sortie = jouer(attente, vers_main=sa_pr, commits="aaa fix: x (#1)", verdict=verdict)
    assert code == 1 and sortie.startswith("STOP "), "seul, l'arrêt reste un arrêt"


# ── La nuit : ni fusion ni déploiement pendant la bascule et les sauvegardes ─


def _fusion_du_train() -> str:
    """L'étape 4 du conducteur, telle quelle : attente de la CI, fenêtre, relectures, fusion."""
    source = CONDUCTEUR.read_text(encoding="utf-8")
    debut = source.index("  # ── 4. Fusion du train")
    return "if true; then\n" + source[debut : source.index("# ── 5. Après la fusion", debut)]


def _train(jouer, fin_ci: str, **conduite):
    sa_pr = [{"number": 9, "headRefName": "dev", "author": {"login": AUTEUR}}]
    seul = {"vers_main": sa_pr, "commits": "aaa fix: x (#1)", "verdict": "FUSIONNER"}
    return jouer(_fusion_du_train(), depart="23:59", fin_ci=fin_ci, **seul, **conduite)


@pytest.mark.parametrize("fin_ci", ["00:45", "01:29", "01:30", "02:00", "04:29"])
def test_parti_avant_la_bascule_le_robot_ne_fusionne_pas_si_la_ci_finit_dedans(jouer, fin_ci):
    """Dès 00:45 : la version fusionnée se déploierait dans la fenêtre. Un report (3), pas un
    arrêt (1) qui suspendrait toute livraison."""
    code, sortie = _train(jouer, fin_ci)
    assert code == 3 and "REPORTÉ trop près de la fenêtre de bascule" in sortie
    assert "FUSION" not in sortie


@pytest.mark.parametrize("fin_ci", ["00:45", "01:29", "01:30", "02:00", "04:29"])
def test_au_poste_la_meme_borne_arrete_la_fusion_de_main(jouer, fin_ci):
    """Avant, le conducteur au poste fusionnait à 01:29 : la version se déployait pendant la
    bascule."""
    code, sortie = _train(jouer, fin_ci, sans_noeud="")
    assert code == 1 and "STOP trop près de la bascule" in sortie
    assert "FUSION" not in sortie


def test_une_urgence_leve_la_marge_et_s_ecrit_au_journal(jouer):
    code, sortie = _train(jouer, "01:29", sans_noeud="", raison="faille corrigée")
    assert code == 0 and "FUSION 9" in sortie
    assert "URGENCE" in sortie and "faille corrigée" in sortie


def test_une_urgence_ne_leve_ni_la_bascule_ni_la_borne_du_robot(jouer):
    assert "FUSION" not in _train(jouer, "01:30", sans_noeud="", raison="panne")[1]
    assert "FUSION" not in _train(jouer, "01:29", raison="panne")[1]


@pytest.mark.parametrize("sans_noeud", ["", "1"], ids=["au poste", "robot"])
@pytest.mark.parametrize("fin_ci", ["00:44", "04:30"])
def test_hors_de_la_fenetre_le_meme_train_fusionne(jouer, fin_ci, sans_noeud):
    """Le témoin : sans lui, le test d'au-dessus passerait aussi sur un banc qui ne fusionne
    jamais."""
    code, sortie = _train(jouer, fin_ci, sans_noeud=sans_noeud)
    assert code == 0 and "FUSION 9" in sortie


@pytest.mark.parametrize("sans_noeud", ["", "1"], ids=["au poste", "robot"])
def test_l_heure_se_relit_juste_avant_la_fusion(jouer, sans_noeud):
    """La garde de l'appelant et les relectures prennent du temps : l'heure se relit après."""
    seul = {"commits": "aaa fix: x (#1)", "depart": "01:29", "sans_noeud": sans_noeud}
    code, sortie = jouer("fusionner 9", **seul)
    assert code == (3 if sans_noeud else 1) and "FUSION" not in sortie


def test_au_poste_un_lot_entre_dans_dev_la_nuit(jouer):
    """Une fusion dans `dev` ne déploie rien : la borne ne vaut que pour `main`."""
    code, sortie = jouer("fusionner 7", depart="02:00", sans_noeud="")
    assert code == 0 and "FUSION 7" in sortie

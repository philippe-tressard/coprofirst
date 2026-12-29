"""Le CORRECTIF d'un bug réel, proposé par le robot (spec `remontee-bugs.md` §5, palier 2,
#3735).

Un ticket que le tri a jugé `bug réel` passe à un second agent, le CORRECTEUR : il lit le
signalement, écrit un correctif et le test qui le prouve dans un clone du logiciel, sans
rien exécuter. Le workflow du dépôt privé enchaîne ensuite des étapes séparées, chacune
avec ses seuls secrets (`infra/signalements/tri-signalements.yml`), et ce module, PUR, en
juge chaque sortie :

1. **La preuve se mesure** : le test du correcteur échoue sur le code d'avant, passe sur
   le code d'après (`Epreuve`) — joué par le script, dans une étape sans aucun secret,
   puisque c'est du code écrit par un agent qui a lu un texte hostile.
2. **La classe se calcule sur le diff** (`classer`), jamais sur ce que l'agent en dit :
   limité, important ou sensible (§5). Un correctif SENSIBLE n'est jamais poussé.
3. **Un RELECTEUR relit le diff sans voir le signalement** (`Relecture`) : son étape ne
   reçoit ni le ticket ni le résumé du correcteur, tiré du signalement.
4. **Rien du ticket n'entre dans le dépôt public, sauf son numéro** : branche, commit,
   titre et corps de la PR sont des gabarits fixes ; le diff est refusé s'il porte un
   motif de secret, une adresse, un téléphone ou un mot du signalement que le code ne
   connaissait pas (`contenu_suspect`) — un nom de personne recopié dans un test.
5. **Le correcteur ouvre une PR vers `dev` et s'arrête** : la fusion, la retenue et la MEP
   sont le palier 3 (`livraison`).

Le résumé du correcteur et les remarques du relecteur restent dans le ticket privé, en
bloc averti sous une ligne fixe, comme l'analyse du tri.
"""

from __future__ import annotations

import difflib
import re
from typing import Callable, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.utils.remontees_bug import contrat, tri

#: L'étiquette que le tri pose sur un bug réel : elle désigne les tickets à corriger.
BUG_REEL = tri.ETATS[tri.BUG_REEL][0]
#: Les issues du palier, posées sur le ticket : l'une ou l'autre, jamais deux passages.
PROPOSE = "correctif proposé"
LAISSE = "correctif laissé à l'éditeur"

#: Les outils du correcteur : lire, chercher, lister, et écrire dans le clone — rien qui
#: exécute. Ceux du relecteur : la lecture seule du tri.
OUTILS_CORRECTEUR = ("Read", "Grep", "Glob", "Edit", "Write")
OUTILS_RELECTEUR = tri.OUTILS_AGENT

#: Les classes du §5, calculées sur le diff.
LIMITE, IMPORTANT, SENSIBLE = "limité", "important", "sensible"
FICHIERS_MAX = 3
LIGNES_MAX = 100
#: Au plus ce nombre de fichiers de test par correctif.
TESTS_MAX = 5

#: Un test que le correcteur nomme : un module pytest de l'API, seul à se prouver ici.
TEST_PROUVABLE = re.compile(r"api/tests/test_[a-z0-9_]+\.py")
#: Ce qui compte pour un test, hors des plafonds de taille.
_TESTS = (re.compile(r"^api/tests/"), re.compile(r"^front/e2e/"), re.compile(r"\.(test|spec)\.ts$"))
#: Le correctif ne touche que l'API et le site : tout autre chemin est sensible.
_RACINES = ("api/", "front/")
#: Auth, droits, secrets, workflows, infra (§5) — et le robot lui-même.
_SENSIBLES = (
    "api/app/auth/",
    "api/app/registre/",
    "api/app/utils/visibility/",
    "api/app/utils/remontees_bug/",
    "api/app/utils/fichiers.py",
    "api/app/utils/journal_securite.py",
    "api/app/utils/limiter.py",
    "api/app/utils/leurres.py",
    "api/app/utils/mots_de_passe",
    "api/app/config.py",
    "api/app/contexte.py",
    "api/app/intergiciels.py",
    "api/scripts/",
    "api/Dockerfile",
    "api/start.sh",
    "front/src/hooks",
    "front/Dockerfile",
    "front/svelte.config",
    # Ce que la CI exécute pour juger (#3735, palier 3) : un robot qui livre ne touche ni
    # aux contrôles, ni à la configuration qui les lance, ni au registre des paquets.
    "front/scripts/",
    "front/vite.config",
    "front/playwright.config",
    "front/eslint.config",
    "front/.npmrc",
    "api/tests/conftest.py",
    "api/tests/aides_",
    "api/ruff.toml",
    "api/pytest.ini",
    # Ce que les scripts du robot CHARGENT (avec un jeton d'écriture pour le livreur) : la
    # liste est confrontée à leurs imports réels (`test_remontees_bug_livreur.py`).
    "api/requirements",
    "api/app/__init__.py",
    "api/app/boucle.py",
    "api/app/connexions_tenues.py",
    "api/app/erreurs_validation.py",
    "api/app/requetes_en_cours.py",
    "api/app/route_servie.py",
    "api/app/schemas_communs.py",
    "api/app/models/",
    "api/app/utils/__init__.py",
    "api/app/utils/annonce_hall",
    "api/app/utils/assiste_ia.py",
    "api/app/utils/batiments.py",
    "api/app/utils/cache_relu.py",
    "api/app/utils/corrections",
    "api/app/utils/dates_fr.py",
    "api/app/utils/depots.py",
    # La santé sur laquelle le failover décide, et que l'annonce de l'état du site atteste.
    "api/app/utils/etat_base.py",
    "api/app/utils/demo.py",
    "api/app/utils/extrait_texte.py",
    "api/app/utils/gestes_http.py",
    "api/app/utils/glossaire.py",
    "api/app/utils/horloge.py",
    "api/app/utils/html_sur.py",
    "api/app/utils/langue.py",
    "api/app/utils/palettes.py",
    "api/app/utils/pdf_theme.py",
    "api/app/utils/perimetres/",
    "api/app/utils/reseau.py",
    "api/app/utils/saisi_pour.py",
    "api/app/utils/signatures_fichiers.py",
    "api/app/utils/slug.py",
    "api/app/utils/stockage.py",
    "api/app/utils/texte_brut.py",
    "api/app/utils/tours.py",
    "api/app/utils/valeurs.py",
)
#: Ce qu'une app installée lit : un changement s'y juge avec les versions en circulation.
_CONTRAT = ("api/app/contrat/", "front/tables-clients.json")
#: Les raisons « important » qui se citent ailleurs (`livraison.A_LA_MAIN`).
MIGRATION, DEPENDANCE, JURIDIQUE = "une migration", "une dépendance", "un texte juridique"
CONTRAT = "le contrat de l'API"
_MIGRATIONS = ("api/alembic/", "api/alembic_plateforme/")
_DEPENDANCES = re.compile(r"(^|/)(requirements[^/]*\.txt|package(-lock)?\.json|pyproject\.toml)$")
_JURIDIQUE = re.compile(r"(contenus_legaux|textes_legaux|politique|mentions|cgu)", re.IGNORECASE)
_ROUTE = re.compile(r"^\s*@\w*router\.(get|post|put|patch|delete)\(")

#: Les motifs qu'aucune ligne poussée ne porte (§4) : secrets, adresses, téléphones.
_SECRETS = re.compile(
    r"(sk-ant-|gh[pousr]_[A-Za-z0-9]{20}|github_pat_|-----BEGIN|xox[abp]-|AKIA[0-9A-Z]{16})"
)
_COURRIEL = re.compile(r"[\w.+-]+@([\w-]+\.)+[a-z]{2,}", re.IGNORECASE)
_HOTES_FICTIFS = re.compile(
    r"@(exemple\.test|example\.(com|org|net)|[\w.-]+\.(example|invalid|test))$"
)
_TELEPHONE = re.compile(r"(\+33\s?|\b0)[1-9](?:[ .-]?\d{2}){4}\b")
#: Un mot du signalement : quatre lettres ou plus.
_MOT = re.compile(r"[^\W\d_]{4,}")


class Correctif(BaseModel):
    """Ce que rend le correcteur — fermé, comme le verdict du tri."""

    model_config = ConfigDict(extra="forbid")

    cas: Literal["corrige", "renonce"]
    #: Pour l'éditeur seul : ce qui a été changé, et pourquoi — ou pourquoi il renonce.
    resume: str = Field(min_length=1, max_length=tri.ANALYSE_MAX)
    #: Les modules de test qui prouvent le correctif (`TEST_PROUVABLE`).
    tests: list[str] = Field(default_factory=list, max_length=TESTS_MAX)

    @model_validator(mode="after")
    def _tests_du_cas(self) -> Correctif:
        if (self.cas == "corrige") != bool(self.tests):
            raise ValueError("un correctif, et lui seul, nomme ses tests")
        if any(not TEST_PROUVABLE.fullmatch(t) for t in self.tests):
            raise ValueError("un test hors de api/tests/test_*.py")
        return self


class Relecture(BaseModel):
    """Ce que rend le relecteur, qui n'a vu que le diff."""

    model_config = ConfigDict(extra="forbid")

    avis: Literal["approuve", "refuse"]
    remarques: str = Field(min_length=1, max_length=tri.ANALYSE_MAX)


class Epreuve(BaseModel):
    """Les codes de sortie de pytest sur les tests du correcteur, avant et après."""

    model_config = ConfigDict(extra="forbid")

    avant: int
    apres: int

    @property
    def prouve(self) -> bool:
        """Le test échoue sur le code d'avant (1 : des tests en échec, pas une collecte
        cassée) et passe sur le code d'après."""
        return self.avant == 1 and self.apres == 0


class Fichier(BaseModel):
    """Un fichier du diff, tel que le patch le décrit."""

    model_config = ConfigDict(extra="forbid")

    chemin: str
    ajoutees: list[str] = Field(default_factory=list)
    retirees: list[str] = Field(default_factory=list)
    #: Créé, supprimé, renommé ou binaire : autre chose qu'une modification de texte.
    nature: Literal["modifie", "cree", "supprime", "renomme", "binaire"] = "modifie"

    @property
    def est_test(self) -> bool:
        return any(m.search(self.chemin) for m in _TESTS)


class Decision(BaseModel):
    """Ce que le robot fait du correctif : la PR, ou le ticket laissé à l'éditeur."""

    model_config = ConfigDict(extra="forbid")

    proposer: bool
    classe: str = ""
    #: Des phrases fixes du robot, jamais un mot de l'agent ni du signalement.
    raisons: list[str] = Field(default_factory=list)

    @property
    def etiquette(self) -> str:
        return PROPOSE if self.proposer else LAISSE


# ── Quels tickets, et le patch lu ───────────────────────────────────────────


def a_corriger(etiquettes: list[str]) -> bool:
    """PURE. Un bug réel du tri, qui n'a pas encore eu son passage de correction."""
    return (
        tri.ETIQUETTE_PERMANENTE in etiquettes
        and BUG_REEL in etiquettes
        and PROPOSE not in etiquettes
        and LAISSE not in etiquettes
    )


def fichiers_du_patch(patch: str) -> list[Fichier]:
    """PURE. Les fichiers d'un `git diff` unifié, avec leurs lignes ajoutées et retirées."""
    fichiers: list[Fichier] = []
    for ligne in (patch or "").splitlines():
        if m := re.match(r"^diff --git a/(\S+) b/(\S+)$", ligne):
            nature = "renomme" if m.group(1) != m.group(2) else "modifie"
            fichiers.append(Fichier(chemin=m.group(2), nature=nature))
        elif not fichiers:
            continue
        elif ligne.startswith(("new file mode", "deleted file mode", "Binary files", "rename ")):
            courant = fichiers[-1]
            if courant.nature == "modifie":
                courant.nature = {"n": "cree", "d": "supprime", "B": "binaire"}.get(
                    ligne[0], "renomme"
                )
        elif ligne.startswith("+") and not ligne.startswith("+++"):
            fichiers[-1].ajoutees.append(ligne[1:])
        elif ligne.startswith("-") and not ligne.startswith("---"):
            fichiers[-1].retirees.append(ligne[1:])
    return fichiers


def classer(fichiers: list[Fichier]) -> tuple[str, list[str]]:
    """PURE. La classe du correctif (§5) et ce qui l'a décidée, en phrases fixes."""
    sensibles = [
        f.chemin
        for f in fichiers
        if not f.chemin.startswith(_RACINES)
        or f.chemin.startswith(_SENSIBLES)
        or f.nature in ("supprime", "renomme", "binaire")
    ]
    if sensibles:
        return SENSIBLE, [
            f"chemin sensible ou geste hors modification : {len(sensibles)} fichier(s)"
        ]
    code = [f for f in fichiers if not f.est_test]
    raisons = []
    if len(code) > FICHIERS_MAX:
        raisons.append(f"plus de {FICHIERS_MAX} fichiers applicatifs")
    if sum(len(f.ajoutees) + len(f.retirees) for f in code) > LIGNES_MAX:
        raisons.append(f"plus de {LIGNES_MAX} lignes hors tests")
    if any(f.chemin.startswith(_MIGRATIONS) for f in fichiers):
        raisons.append(MIGRATION)
    if any(f.chemin.startswith(_CONTRAT) for f in fichiers):
        raisons.append(CONTRAT)
    if any(_DEPENDANCES.search(f.chemin) for f in fichiers):
        raisons.append(DEPENDANCE)
    if any(_ROUTE.match(ligne) for f in code for ligne in f.ajoutees + f.retirees):
        raisons.append("une route ajoutée ou retirée")
    if any(f.chemin.endswith(".svelte") and f.retirees for f in code):
        raisons.append("des lignes d'écran retirées")
    if any(_JURIDIQUE.search(f.chemin) for f in code):
        raisons.append(JURIDIQUE)
    if any(f.est_test and f.retirees for f in fichiers):
        raisons.append("des lignes de test retirées")
    return (IMPORTANT if raisons else LIMITE), raisons


def mots(texte: str) -> set[str]:
    """PURE. Les mots d'un texte, en minuscules — quatre lettres ou plus."""
    return {m.lower() for m in _MOT.findall(texte or "")}


def contenu_suspect(
    fichiers: list[Fichier], signalement: str, connu: Callable[[str], bool]
) -> list[str]:
    """PURE. Ce qui interdit de pousser le diff dans le dépôt public (§4), en phrases fixes
    qui ne citent rien. `connu(mot)` : le mot existait-il déjà dans le code d'avant ?"""
    ajoutees = [ligne for f in fichiers for ligne in f.ajoutees]
    raisons = []
    if any(_SECRETS.search(ligne) for ligne in ajoutees):
        raisons.append("un motif de secret dans le diff")
    courriels = (m.group(0) for ligne in ajoutees for m in _COURRIEL.finditer(ligne))
    if any(not _HOTES_FICTIFS.search(c.lower()) for c in courriels):
        raisons.append("une adresse de courriel réelle dans le diff")
    if any(_TELEPHONE.search(ligne) for ligne in ajoutees):
        raisons.append("un numéro de téléphone dans le diff")
    communs = mots(signalement) & mots("\n".join(ajoutees))
    etrangers = {m for m in communs if not connu(m)}
    if etrangers:
        raisons.append(f"{len(etrangers)} mot(s) du signalement que le code ne connaissait pas")
    return raisons


def decider(
    correctif: Optional[Correctif],
    fichiers: list[Fichier],
    epreuve: Optional[Epreuve],
    relecture: Optional[Relecture],
    suspects: list[str],
) -> Decision:
    """PURE. La PR, si tout tient ; sinon le ticket laissé à l'éditeur, avec ses raisons."""
    if correctif is None:
        return Decision(proposer=False, raisons=["correcteur indisponible ou sortie non conforme"])
    if correctif.cas == "renonce":
        return Decision(proposer=False, raisons=["le correcteur renonce"])
    classe, raisons = classer(fichiers)
    refus = []
    if not fichiers:
        refus.append("diff vide")
    if not set(correctif.tests) <= {f.chemin for f in fichiers}:
        refus.append("un test nommé n'est pas dans le diff")
    if classe == SENSIBLE:
        refus.append("correctif sensible : jamais poussé par le robot")
    if epreuve is None or not epreuve.prouve:
        refus.append("le test n'échoue pas avant ou ne passe pas après")
    if relecture is None or relecture.avis != "approuve":
        refus.append("relecture refusée ou absente")
    refus += suspects
    return Decision(proposer=not refus, classe=classe, raisons=refus or raisons)


#: Ce que le diff ne lit jamais dans l'arbre du correcteur.
IGNORES = frozenset({".git", "node_modules", "__pycache__", ".svelte-kit", ".pytest_cache"})


def diff_fichier(chemin: str, avant: Optional[str], apres: Optional[str]) -> str:
    """PURE. Le diff d'un fichier, au format que `git apply` et `fichiers_du_patch` lisent.
    `None` : absent de ce côté. Calculé ici, et non par `git diff` dans l'arbre du
    correcteur : il a pu y écrire une configuration git qui exécuterait une commande."""
    if avant == apres:
        return ""
    entete = [f"diff --git a/{chemin} b/{chemin}"]
    if avant is None:
        entete.append("new file mode 100644")
    elif apres is None:
        entete.append("deleted file mode 100644")
    lignes = difflib.unified_diff(
        (avant or "").splitlines(keepends=True),
        (apres or "").splitlines(keepends=True),
        "/dev/null" if avant is None else f"a/{chemin}",
        "/dev/null" if apres is None else f"b/{chemin}",
    )
    corps = "".join(
        ligne if ligne.endswith("\n") else ligne + "\n\\ No newline at end of file\n"
        for ligne in lignes
    )
    return "\n".join(entete) + "\n" + corps


def diff_binaire(chemin: str) -> str:
    """PURE. Un fichier qui n'est pas du texte : nommé, jamais appliqué (sensible)."""
    return f"diff --git a/{chemin} b/{chemin}\nBinary files a/{chemin} and b/{chemin} differ\n"


# ── Ce qui part au dépôt public : des gabarits fixes, le numéro seul ────────


def branche(numero: int) -> str:
    return f"robot/signalement-{int(numero)}"


def titre_pr(numero: int) -> str:
    return f"fix: correctif proposé par le robot de tri — signalement n° {int(numero)}"


def message_commit(numero: int) -> str:
    return f"{titre_pr(numero)}\n\nRelu par un second agent."


def corps_pr(numero: int, decision: Decision, epreuve: Epreuve) -> str:
    """PURE. Le corps de la PR : des faits du robot, rien de l'agent ni du signalement."""
    lignes = [
        f"Correctif proposé par le robot de tri pour le signalement n° {int(numero)} du dépôt"
        " privé des signalements (#3735, palier 2).",
        "",
        f"- Classe calculée sur le diff : **{decision.classe}**"
        + (f" ({', '.join(decision.raisons)})" if decision.raisons else ""),
        f"- Épreuve : pytest rend {epreuve.avant} avant le correctif, {epreuve.apres} après.",
        "- Relu par un second agent, qui n'a pas vu le signalement : approuvé.",
        "",
        "Ce passage ne fusionne pas. La suite se décide sur le ticket : l'éditeur, ou le robot"
        " s'il l'y a autorisé (palier 3).",
    ]
    return "\n".join(lignes)


# ── Ce qui reste dans le ticket privé ───────────────────────────────────────

ENTETE_CORRECTIF = "**Correctif du robot** — pour l'éditeur, rien n'en part vers le dossier"


def commentaire_correctif(
    correctif: Optional[Correctif],
    relecture: Optional[Relecture],
    decision: Decision,
    adresse_pr: str = "",
) -> str:
    """PURE. Le passage de correction, en bloc averti : écrit par des agents dont l'un a lu
    un texte d'utilisateur. Les lignes hors bloc sont fixes."""
    lignes = [ENTETE_CORRECTIF, ""]
    if correctif is not None:
        lignes += ["Résumé du correcteur :", "", *contrat.en_bloc(correctif.resume), ""]
    if relecture is not None:
        lignes += [f"Relecture ({relecture.avis}) :", "", *contrat.en_bloc(relecture.remarques), ""]
    if decision.proposer:
        lignes.append(f"PR ouverte vers `dev`, classe **{decision.classe}** : {adresse_pr}")
    else:
        lignes.append("Laissé à l'éditeur : " + " ; ".join(decision.raisons) + ".")
    return "\n".join(lignes)

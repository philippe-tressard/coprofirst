"""La LIVRAISON d'un correctif du robot (spec `remontee-bugs.md` §5, palier 3, #3735).

Le palier 2 s'arrête à une PR vers `dev`. Ici se décide si elle part en production, quand,
et ce qui l'arrête. Module PUR : `api/scripts/livrer_signalement.py` mesure et joue,
`scripts/poste/conduire-mep.sh --sans-noeud` conduit (workflow
`infra/signalements/livrer-signalements.yml`, dépôt privé). Aucun agent n'intervient.

1. **Tout se rejuge sur la PR réelle**, au moment de partir : son auteur, sa branche, son
   unique commit, la classe recalculée sur son diff, les contrôles que `main` exige.
2. **L'éditeur garde la main** (`mot_de_l_editeur`) : seul un commentaire de son compte
   compte, jamais le ticket, un robot ou une réponse relayée. « STOP » arrête à tout moment ;
   tout autre mot que « OK » SUSPEND jusqu'à son « OK ».
3. **Un correctif important est annoncé, puis retenu `RETENUE`** : l'heure part du
   commentaire d'annonce tel que GitHub l'a daté, et l'annonce nomme le commit — une PR
   modifiée depuis ne part plus.
4. **Un correctif sensible ne part jamais** : le palier 2 ne le pousse pas, et une PR qui le
   serait devenue s'arrête ici.
5. **« Corrigé dans la version X » se constate** : le correctif est dans `main` par son
   CONTENU (un train humain a pu l'emporter), et le site sert cette version.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.utils.dates_fr import datetime_longue_paris
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.remontees_bug import contrat, tri
from app.utils.remontees_bug import correctif as cf

#: Le ticket livré, constaté en production.
DEPLOYE = "déployé"
#: La retenue d'un correctif important, pendant laquelle « STOP » l'arrête (§5).
RETENUE = timedelta(hours=12)
#: Une livraison par jour au plus, tous tickets confondus.
CADENCE = timedelta(hours=24)
#: Une PR s'en propose ; la livrer revient à l'éditeur, quelle que soit la retenue.
A_LA_MAIN = frozenset({cf.MIGRATION, cf.DEPENDANCE, cf.JURIDIQUE, cf.CONTRAT})

#: Au-delà, un contrôle toujours absent ne viendra plus : l'éditeur le sait, au lieu d'une
#: attente sans fin.
ATTENTE_CONTROLES = timedelta(hours=24)
#: Exigés par `main`, joués seulement sur ce qui la vise : une PR vers `dev` ne les a jamais.
#: Le conducteur les attend, lui, sur la PR vers `main`.
CONTROLES_DE_MAIN = frozenset({"Suite pytest sur PostgreSQL"})

#: Les gestes : prévenir et retenir, patienter, conduire la mise en production, rendre le
#: ticket à l'éditeur, constater la correction servie.
ANNONCER, ATTENDRE, LIVRER = "annoncer", "attendre", "livrer"
ARRETER, TERMINER = "arrêter", "terminer"

#: Les premières lignes des commentaires du palier : fixes, jamais une marque du contrat.
_POUR_L_EDITEUR = "— pour l'éditeur, rien n'en part vers le dossier"
ENTETE_ANNONCE = f"**Mise en production annoncée** {_POUR_L_EDITEUR}"
ENTETE_ARRET = f"**Mise en production arrêtée** {_POUR_L_EDITEUR}"
ENTETE_ECHEC = f"**Mise en production interrompue** {_POUR_L_EDITEUR}"
ENTETE_LIVRE = f"**Correctif en production** {_POUR_L_EDITEUR}"
_COMMIT_ANNONCE = re.compile(r"^Commit annoncé : `([0-9a-f]{40})`$", re.MULTILINE)

OK, STOP, AUTRE = "ok", "stop", "autre"
#: Ce que GitHub conclut d'un contrôle sans l'avoir vu échouer.
_VERTS = frozenset({"success", "skipped", "neutral"})


class _Ferme(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Commentaire(tri.Ecrit):
    """Un commentaire du ticket, avec son heure (UTC naïve) et le lien de son auteur."""

    association: str = ""
    cree_le: datetime


class Controle(_Ferme):
    """Un contrôle de la CI sur la tête de la PR. `conclusion` vide : il tourne encore."""

    nom: str
    conclusion: str = ""


class Pr(_Ferme):
    """La PR du robot, telle que GitHub la rend au moment de décider."""

    numero: int
    etat: Literal["ouverte", "fusionnée", "fermée"]
    auteur: str
    branche: str
    #: Le dépôt d'où vient la branche : jamais un fork.
    du_depot: bool
    base: str
    tete: str
    cree_le: datetime
    #: L'auteur de chaque commit : le robot, une seule fois.
    commits: list[str]
    adresse: str
    fichiers: list[cf.Fichier]
    #: Combien de fichiers GitHub compte : un diff mal lu ne se classe pas.
    nb_fichiers: int
    #: `mergeable_state` de GitHub : `clean`, `dirty`, `unknown`…
    fusion: str = "unknown"


class Situation(_Ferme):
    """Tout ce que la décision lit, mesuré par le script."""

    numero: int
    commentaires: list[Commentaire]
    pr: Optional[Pr] = None
    controles: list[Controle] = Field(default_factory=list)
    #: Les contrôles que la protection de `main` exige : jamais recopiés ici.
    exiges: list[str] = Field(default_factory=list)
    #: Le contenu du correctif est-il dans `main` (`contenu_present`) ?
    dans_main: bool = False
    #: `dev` porte-t-elle autre chose que `main` ?
    dev_en_avance: bool = False
    version_main: str = ""
    version_servie: str = ""

    @property
    def servi(self) -> bool:
        """Le site sert la version de `main` — deux versions illisibles ne s'égalent pas."""
        return bool(self.version_main) and self.version_servie == self.version_main


class GesteDeLivraison(_Ferme):
    """Le geste, et sa raison : une phrase du robot, jamais un mot du signalement."""

    geste: Literal["annoncer", "attendre", "livrer", "arrêter", "terminer"]
    raison: str = ""


# ── Quels tickets, et ce que l'éditeur a répondu ────────────────────────────


def a_livrer(etiquettes: list[str]) -> bool:
    """PURE. Un correctif proposé, ni rendu à l'éditeur ni déjà constaté en production."""
    return (
        tri.ETIQUETTE_PERMANENTE in etiquettes
        and cf.PROPOSE in etiquettes
        and cf.LAISSE not in etiquettes
        and DEPLOYE not in etiquettes
    )


def lire_mot(corps: str) -> str:
    """PURE. « ok », « stop » ou « autre » : la première ligne non vide seule — une réponse
    par courriel recopie dessous le message auquel elle répond, qui dit « STOP » et « OK ».
    « OK » se lit strictement ; « stop » ou « non » en tête suffit à arrêter."""
    premiere = next((ligne for ligne in (corps or "").splitlines() if ligne.strip()), "")
    if premiere.lstrip().startswith(">"):
        return AUTRE  # une citation : le mot d'un autre message
    mots = re.findall(r"\w+", premiere.casefold())
    if mots[:1] in (["stop"], ["non"]):
        return STOP
    return OK if mots == ["ok"] else AUTRE


def _du_robot(c: Commentaire, entete: str) -> bool:
    return c.auteur == contrat.ROBOT_DE_TRI and c.corps.startswith(entete)


def _dernier(commentaires: list[Commentaire], entete: str) -> Optional[int]:
    rangs = [i for i, c in enumerate(commentaires) if _du_robot(c, entete)]
    return rangs[-1] if rangs else None


def mot_de_l_editeur(commentaires: list[Commentaire], depuis: Optional[int] = None) -> str:
    """PURE. Ce que l'éditeur a répondu depuis le correctif (ou depuis ce rang), ou une
    chaîne vide. Un « STOP » l'emporte sur tout ce qui suit ; sinon son dernier mot compte,
    et un « OK » ne vaut que pour l'annonce qui le précède."""
    depart = _dernier(commentaires, cf.ENTETE_CORRECTIF) if depuis is None else depuis
    if depart is None:
        return ""
    rang_annonce = _dernier(commentaires, ENTETE_ANNONCE)
    annonce = depart if rang_annonce is None else max(depart, rang_annonce)
    mots = [
        (i, lire_mot(c.corps))
        for i, c in enumerate(commentaires)
        if i > depart
        and c.association in contrat.ASSOCIATIONS_DE_CONFIANCE
        and not c.auteur.endswith("[bot]")
    ]
    if any(mot == STOP for _, mot in mots):
        return STOP
    if not mots:
        return ""
    rang, mot = mots[-1]
    return "" if mot == OK and rang < annonce else mot


def interrompue(commentaires: list[Commentaire]) -> bool:
    """PURE. Une mise en production s'est arrêtée en route, et l'éditeur n'a pas dit « OK »
    depuis. Un « STOP » donné ensuite retire ce ticket (`decider`) : c'est aussi sa reprise."""
    rang = _dernier(commentaires, ENTETE_ECHEC)
    return rang is not None and mot_de_l_editeur(commentaires[rang:], depuis=0) != OK


def suspension(autres: list[Situation], derniere: Optional[datetime], maintenant: datetime) -> str:
    """PURE. Ce qui retient TOUTE livraison, quel que soit le ticket — ou rien. Après un
    incident, le robot ne livre plus avant la reprise de l'éditeur."""
    if en_panne := [s.numero for s in autres if interrompue(s.commentaires)]:
        return f"mise en production interrompue (n° {en_panne[0]}) : « OK » de l'éditeur attendu"
    if any(s.dans_main and not s.servi for s in autres):
        return "un correctif est dans main sans être servi"
    if derniere is not None and maintenant < derniere + CADENCE:
        return "une livraison par jour au plus"
    return ""


# ── Ce qui interdit de partir ───────────────────────────────────────────────


def contenu_present(fichiers: list[cf.Fichier], textes: dict[str, str]) -> bool:
    """PURE. Le correctif est-il dans ces fichiers ? Toutes ses lignes ajoutées y sont.
    Par le contenu, jamais par le commit : un squash le remplace, et un train humain peut
    l'emporter sans fusionner la PR (#3987). Un correctif porte toujours son test : il
    ajoute donc des lignes, et un diff sans ajout ne prouve rien."""
    ajouts = [(f.chemin, ligne) for f in fichiers for ligne in f.ajoutees if ligne.strip()]
    lignes = {chemin: set(texte.splitlines()) for chemin, texte in textes.items()}
    return bool(ajouts) and all(ligne in lignes.get(chemin, set()) for chemin, ligne in ajouts)


def defauts_de_la_pr(pr: Pr, numero: int, tete_annoncee: str = "") -> list[str]:
    """PURE. Ce qui fait que cette PR n'est pas, ou plus, celle que le robot a jugée."""
    defauts = []
    if pr.auteur != contrat.ROBOT_DE_TRI or not pr.du_depot or pr.branche != cf.branche(numero):
        defauts.append("la PR n'est pas celle du robot")
    if pr.base != "dev":
        defauts.append("la PR ne vise pas dev")
    if pr.commits != [contrat.ROBOT_DE_TRI]:
        defauts.append("la PR porte autre chose que le commit du robot")
    if tete_annoncee and tete_annoncee != pr.tete:
        defauts.append("la PR a changé depuis son annonce")
    if not pr.fichiers or len(pr.fichiers) != pr.nb_fichiers:
        defauts.append("diff illisible")
    elif cf.classer(pr.fichiers)[0] == cf.SENSIBLE:
        defauts.append("correctif sensible : jamais livré par le robot")
    elif a_la_main := A_LA_MAIN.intersection(cf.classer(pr.fichiers)[1]):
        defauts.append(f"à livrer par l'éditeur : {', '.join(sorted(a_la_main))}")
    return defauts


def verdict_controles(situation: Situation, maintenant: datetime) -> tuple[str, str]:
    """PURE. (geste, raison) des contrôles : `LIVRER` quand tous ceux que `main` exige sont
    verts, qu'aucun autre n'est rouge et que GitHub dit la PR fusionnable. Une liste
    exigée vide est une mesure manquée, jamais « rien n'est exigé »."""
    if any(c.conclusion and c.conclusion not in _VERTS for c in situation.controles):
        return ARRETER, "un contrôle de la CI est rouge"
    verts = {c.nom for c in situation.controles if c.conclusion}
    exiges = set(situation.exiges) - CONTROLES_DE_MAIN
    if not exiges:
        return ATTENDRE, "les contrôles exigés par main sont illisibles"
    manquants = (exiges - verts) | {c.nom for c in situation.controles if not c.conclusion}
    if manquants:
        raison = f"contrôles attendus : {', '.join(sorted(manquants))}"
        trop = maintenant > situation.pr.cree_le + ATTENTE_CONTROLES
        return (ARRETER if trop else ATTENDRE), raison
    if situation.pr.fusion == "clean":
        return LIVRER, ""
    if situation.pr.fusion == "unknown":
        return ATTENDRE, "GitHub calcule encore l'état de fusion"
    return ARRETER, "la PR ne se fusionne pas dans dev (conflit ou blocage)"


# ── La décision ─────────────────────────────────────────────────────────────


def decider(s: Situation, maintenant: datetime) -> GesteDeLivraison:
    """PURE. Le geste que ce ticket commande maintenant."""
    if s.dans_main:
        if s.servi and not interrompue(s.commentaires):
            return GesteDeLivraison(geste=TERMINER)
        return GesteDeLivraison(geste=ATTENDRE, raison="dans main, à constater sur le site")
    if interrompue(s.commentaires):
        #  Avant tout arrêt automatique : lui retirer ce ticket lèverait la suspension sans
        #  l'éditeur. Seul un « STOP » POSTÉRIEUR à l'incident le retire.
        rang_echec = _dernier(s.commentaires, ENTETE_ECHEC)
        if mot_de_l_editeur(s.commentaires[rang_echec:], depuis=0) == STOP:
            raison = "« STOP » après une interruption : `dev` peut porter le correctif"
            return GesteDeLivraison(geste=ARRETER, raison=raison)
        raison = "mise en production interrompue : « OK » de l'éditeur attendu"
        return GesteDeLivraison(geste=ATTENDRE, raison=raison)
    if _dernier(s.commentaires, cf.ENTETE_CORRECTIF) is None:
        #  Sans ce repère, un « STOP » ne se daterait pas : on ne part pas.
        return GesteDeLivraison(geste=ARRETER, raison="le commentaire du correctif est introuvable")
    if s.pr is None or s.pr.etat == "fermée":
        return GesteDeLivraison(geste=ARRETER, raison="la PR du robot est absente ou fermée")
    mot = mot_de_l_editeur(s.commentaires)
    if s.pr.etat == "fusionnée":
        if mot == STOP:
            return GesteDeLivraison(
                geste=ARRETER,
                raison="« STOP » reçu, mais le correctif est DÉJÀ dans dev : le retirer avant la"
                " prochaine mise en production",
            )
        if not s.dev_en_avance:
            return GesteDeLivraison(geste=ARRETER, raison="fusionné, mais absent de main tel quel")
    elif mot == STOP:
        return GesteDeLivraison(geste=ARRETER, raison="« STOP » de l'éditeur")
    if mot == AUTRE:
        return GesteDeLivraison(geste=ATTENDRE, raison="l'éditeur a écrit : son « OK » est attendu")
    if s.pr.etat == "fusionnée":
        return GesteDeLivraison(
            geste=LIVRER, raison="fusionné dans dev, reste la mise en production"
        )

    rang = _dernier(s.commentaires, ENTETE_ANNONCE)
    annonce = s.commentaires[rang] if rang is not None else None
    commit = _COMMIT_ANNONCE.search(annonce.corps) if annonce else None
    if defauts := defauts_de_la_pr(s.pr, s.numero, commit[1] if commit else ""):
        return GesteDeLivraison(geste=ARRETER, raison=" ; ".join(defauts))
    geste, raison = verdict_controles(s, maintenant)
    if geste != LIVRER:
        return GesteDeLivraison(geste=geste, raison=raison)
    if cf.classer(s.pr.fichiers)[0] == cf.IMPORTANT:
        if annonce is None or commit is None:
            return GesteDeLivraison(geste=ANNONCER)
        if mot != OK and maintenant < annonce.cree_le + RETENUE:
            return GesteDeLivraison(geste=ATTENDRE, raison="retenue de l'annonce en cours")
    return GesteDeLivraison(geste=LIVRER)


# ── Ce qui s'écrit : des gabarits fixes ─────────────────────────────────────


def annonce(pr: Pr, editeur: str, maintenant: datetime) -> str:
    """PURE. L'annonce d'un correctif important. La mention de l'éditeur garantit l'avis
    par courriel, auquel il répond."""
    classe, raisons = cf.classer(pr.fichiers)
    depart = datetime_longue_paris(maintenant + RETENUE, LANGUE_PAR_DEFAUT)
    return "\n".join(
        [
            ENTETE_ANNONCE,
            "",
            f"@{editeur} Correctif **{classe}** ({', '.join(raisons)}), relu et contrôles verts :"
            f" {pr.adresse}",
            f"Commit annoncé : `{pr.tete}`",
            "",
            f"Mise en production à partir du {depart}.",
            "Répondez **STOP** pour l'arrêter, **OK** pour ne pas attendre. Toute autre réponse"
            " la suspend jusqu'à votre « OK ».",
        ]
    )


def interruption(editeur: str, passage: str) -> str:
    """PURE. Une mise en production commencée et non menée à son terme."""
    return "\n".join(
        [
            ENTETE_ECHEC,
            "",
            f"@{editeur} Le robot s'est arrêté en route : {passage}",
            "Il ne livre plus rien d'ici votre reprise. Vérifiez `dev`, `main` et le site, puis"
            " répondez **OK** pour qu'il reprenne, ou **STOP** pour lui retirer ce ticket : il"
            " reprendra alors les autres.",
        ]
    )


def planifier(
    s: Situation, d: GesteDeLivraison, editeur: str, maintenant: datetime
) -> Optional[tri.Plan]:
    """PURE. Ce que la décision écrit au ticket — `None` : rien."""
    if d.geste == ANNONCER:
        return tri.Plan(
            commentaires=[annonce(s.pr, editeur, maintenant)], poser=(cf.PROPOSE,), retirer=()
        )
    if d.geste == ARRETER:
        corps = f"{ENTETE_ARRET}\n\n@{editeur} Laissé à l'éditeur : {d.raison}."
        return tri.Plan(commentaires=[corps], poser=(cf.LAISSE,), retirer=(cf.PROPOSE,))
    if d.geste == TERMINER:
        correction = contrat.ecrire_entrant(
            contrat.Entrant(type=contrat.CORRECTION, version=s.version_servie)
        )
        livre = f"@{editeur} Version {s.version_servie}, servie par le site : {s.pr.adresse}"
        ecrits = [f"{ENTETE_LIVRE}\n\n{livre}", correction]
        #  Un passage coupé entre le message et l'étiquette ne prévient pas l'auteur deux fois.
        if any(
            c.auteur == contrat.ROBOT_DE_TRI
            and (lu := contrat.lire_entrant(c.corps)) is not None
            and lu.type == contrat.CORRECTION
            for c in s.commentaires
        ):
            ecrits = []
        return tri.Plan(commentaires=ecrits, poser=(DEPLOYE,), retirer=(), clore="completed")
    return None


def titre_du_train(numero: int) -> str:
    """PURE. Le titre de la PR vers `main` ; `{version}` est la marque du conducteur."""
    return f"fix: {{version}} — correctif du robot, signalement n° {int(numero)} (#3735)"


def corps_du_train(numero: int, pr: int) -> str:
    return "\n".join(
        [
            f"Correctif du signalement n° {int(numero)} (dépôt privé), livré par le robot : PR"
            f" #{int(pr)}, prouvée par son test, relue par un second agent, contrôles verts.",
            "",
            "Pré-check des nœuds : INCONNU — le robot ne les atteint pas ; les points non mesurés"
            " sont nommés dans `scripts/poste/precheck-sans-noeud.sh`. Il ne part que seul, et"
            " constate ensuite la version et le contrat servis, et que la base répond.",
        ]
    )

"""Le TRI d'un signalement par le robot (spec `remontee-bugs.md` §5, lot 4, #3735).

Un agent lit le signalement — un texte d'utilisateur, donc hostile par hypothèse — et le
code, en lecture seule, sans jeton ni réseau. Il ne rend qu'un VERDICT, au format fermé
ci-dessous. Ce module, pur, le juge puis le traduit en gestes ; le script du workflow du
dépôt privé (`api/scripts/trier_signalement.py`) les joue sous l'identité de l'App robot.

1. **L'agent n'écrit rien lui-même.** Tout ce qui atteint le ticket ou le dossier passe par
   `Verdict` (extra interdit, listes fermées, plafonds) puis par `planifier`.
2. **Ce qui atteint le dossier** est un message du contrat (`contrat.ecrire_entrant`) : une
   question en texte brut, une catégorie de la liste fermée, une clôture. Rien d'autre.
3. **L'agent ne lit que ce signalement** : jamais le titre ni le texte d'un autre, que sa
   question porterait au dossier de l'auteur. Le doublon attend donc un palier où sa
   détection ne peut rien écrire au dossier.
4. **L'analyse reste dans le ticket**, pour l'éditeur : en bloc averti, sous une première
   ligne fixe, pour qu'aucune marque `coprofirst:` écrite par l'agent ne soit relue.
5. **Un agent indisponible ne consomme rien** : le ticket reste en attente, le passage
   échoue (`INDISPONIBLE`). Seul un verdict reçu mais non conforme part à l'éditeur.
6. **L'étiquette `signalement-utilisateur` n'est jamais retirée** : la purge la lit (§8).
7. Le tri juge et propose ; il ne corrige ni ne déploie : le correctif d'un bug réel est le
   palier 2 (`correctif`), la fusion et la MEP le palier 3.
8. **Un agent qui ne peut pas lire n'a pas jugé** (#3735) : ses outils se relisent dans la
   sortie du CLI (`OUTILS_AGENT`). Le 21/12/2026, `--bare` ne lui laissait que `Read` : sans
   Glob ni Grep, il n'a rien trouvé et a reposé une question. Un écart rend `INDISPONIBLE`.
"""

from __future__ import annotations

import json
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.utils.remontees_bug import contrat

#: Les cas du §5 que ce palier sait reconnaître.
QUESTION, COPROPRIETE, EVOLUTION = "question", "copropriete", "evolution"
BUG_REEL, NON_REPRODUIT = "bug_reel", "non_reproduit"

#: Les étiquettes d'état (lot 1, posées sur le dépôt privé).
A_TRIER = "à trier"
ETIQUETTE_PERMANENTE = "signalement-utilisateur"
ETATS = {
    QUESTION: ("question posée",),
    COPROPRIETE: ("reclassé",),
    EVOLUTION: ("évolution", "en attente de validation"),
    BUG_REEL: ("bug réel",),
    NON_REPRODUIT: ("non reproduit",),
}
QUESTION_POSEE = ETATS[QUESTION][0]
#: Ce qui ne se rejoue pas à l'aveugle attend l'éditeur.
A_EXAMINER = ("en attente de validation",)
#: Au-delà, l'auteur n'est plus questionné : l'éditeur reprend le signalement.
QUESTIONS_MAX = 2

#: Le plafond de l'analyse laissée à l'éditeur dans le ticket.
ANALYSE_MAX = 6000
#: Les premières lignes des commentaires du robot : fixes, jamais une marque du contrat.
ENTETE_ANALYSE = "**Analyse du robot de tri** — pour l'éditeur, rien n'en part vers le dossier"
ENTETE_ILLISIBLE = "**Robot de tri** — verdict non conforme, signalement laissé à l'éditeur"
ASSEZ_DE_QUESTIONS = (
    f"L'auteur a déjà reçu {QUESTIONS_MAX} questions : la suivante est laissée à l'éditeur."
)

#: L'issue d'un passage de l'agent.
RECU, NON_CONFORME, INDISPONIBLE = "reçu", "non conforme", "indisponible"

#: Les outils de l'agent, et eux seuls : lire, chercher, lister — dans l'ordre de `--tools`.
OUTILS_AGENT = ("Read", "Grep", "Glob")
#: L'outil que le CLI ajoute pour rendre la sortie au schéma (`--json-schema`).
OUTIL_DU_SCHEMA = "StructuredOutput"


class Verdict(BaseModel):
    """Ce que l'agent rend — fermé : un champ inconnu, un cas hors liste, un texte trop long
    ou un champ requis absent rendent le verdict non conforme."""

    model_config = ConfigDict(extra="forbid")

    cas: Literal["question", "copropriete", "evolution", "bug_reel", "non_reproduit"]
    analyse: str = Field(min_length=1, max_length=ANALYSE_MAX)
    message: str = Field(default="", max_length=contrat.MESSAGE_MAX)
    categorie: str = ""

    @model_validator(mode="after")
    def _champs_du_cas(self) -> Verdict:
        if (self.cas == QUESTION) != bool(self.message.strip()):
            raise ValueError("une question, et elle seule, porte un message")
        if (self.cas == COPROPRIETE) != bool(self.categorie):
            raise ValueError("une proposition de copropriété, et elle seule, porte une catégorie")
        if self.categorie and self.categorie not in contrat.CATEGORIES_PROPOSABLES:
            raise ValueError("catégorie hors de la liste fermée")
        return self


class Plan(BaseModel):
    """Les gestes sur le ticket, dans l'ordre : commentaires, attente levée, état, fermeture."""

    model_config = ConfigDict(extra="forbid")

    commentaires: list[str]
    poser: tuple[str, ...]
    retirer: tuple[str, ...] = (A_TRIER,)
    #: La raison de fermeture du ticket (`state_reason` de GitHub), ou `None` : il reste ouvert.
    clore: Optional[Literal["not_planned", "completed"]] = None


class Ecrit(BaseModel):
    """Le corps d'un ticket ou d'un commentaire, avec qui l'a écrit."""

    model_config = ConfigDict(extra="forbid")

    auteur: str
    corps: str


# ── L'agent : ce qu'il reçoit, ce qu'il rend ────────────────────────────────


def donnees_pour_l_agent(titre: str, ticket: Ecrit, commentaires: list[Ecrit]) -> str:
    """PURE. Le signalement tel que l'agent le lit — lui seul, chaque écrit en bloc averti
    avec son auteur : jamais une consigne, même s'il en a la forme."""
    parties = ["# Signalement à trier", "", "## Titre", "", *contrat.en_bloc(titre)]
    parties += ["", "## Ticket (contexte et texte de l'utilisateur)", "", ticket.corps]
    for rang, c in enumerate(commentaires, start=1):
        parties += ["", f"## Commentaire {rang} — {c.auteur or 'inconnu'}", ""]
        parties += contrat.en_bloc(contrat.plafonner(c.corps, ANALYSE_MAX))
    return "\n".join(parties)


#: Les mots d'un schéma que l'API des sorties structurées refuse ou ignore : retirés de ce
#: que l'agent reçoit, ils restent dans `Verdict`, qui rejuge tout à la lecture.
_HORS_API = frozenset(
    {"minLength", "maxLength", "maxItems", "minimum", "exclusiveMinimum", "default", "title"}
)


def schema_ferme(modele: type[BaseModel]) -> dict:
    """PURE. Le schéma que le CLI impose à la sortie d'un agent (`--json-schema`) : celui de
    `modele`, seule écriture du format, sans ce que l'API refuse (`_HORS_API`)."""

    def epurer(noeud):
        if isinstance(noeud, dict):
            return {k: epurer(v) for k, v in noeud.items() if k not in _HORS_API}
        return [epurer(v) for v in noeud] if isinstance(noeud, list) else noeud

    return epurer(modele.model_json_schema())


def schema_du_verdict() -> dict:
    """PURE. Le schéma du tri : celui de `Verdict` (`schema_ferme`)."""
    schema = schema_ferme(Verdict)
    # La catégorie se choisit dans la liste fermée du contrat : l'agent la reçoit.
    schema["properties"]["categorie"]["enum"] = sorted(contrat.CATEGORIES_PROPOSABLES)
    return schema


def lire_verdict(brut: str, modele: type[BaseModel] = Verdict) -> Optional[BaseModel]:
    """PURE. Le verdict (JSON) au format `modele`, ou `None` s'il n'est pas conforme."""
    try:
        return modele.model_validate_json(brut)
    except ValueError:
        return None


def _evenements(sortie: str) -> list[dict]:
    """PURE. Les évènements du flux `--output-format stream-json`, un objet JSON par ligne."""
    lus = []
    for ligne in (sortie or "").splitlines():
        try:
            evenement = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(evenement, dict):
            lus.append(evenement)
    return lus


def _outils_recus(evenements: list[dict]) -> Optional[set[str]]:
    """PURE. Les outils que le CLI a donnés à l'agent (évènement `init`), sans l'outil du schéma."""
    init = next(
        (e for e in evenements if e.get("type") == "system" and e.get("subtype") == "init"), None
    )
    outils = init.get("tools") if init else None
    return set(outils) - {OUTIL_DU_SCHEMA} if isinstance(outils, list) else None


def lire_sortie_agent(
    sortie: str, modele: type[BaseModel] = Verdict, outils: tuple[str, ...] = OUTILS_AGENT
) -> tuple[str, Optional[BaseModel]]:
    """PURE. L'issue d'un passage de `claude -p --output-format stream-json --verbose`.

    Une sortie illisible, une erreur (clé refusée, API en panne) ou des outils qui ne sont
    pas exactement `outils` rendent `INDISPONIBLE` : rien ne se joue, et le ticket
    reste en attente. Une réponse menée à son terme dont le verdict n'est pas conforme à
    `modele`, ou un passage arrêté par son plafond (budget, tours) — il a coûté, le rejouer
    coûterait encore —, rendent `NON_CONFORME` : le signalement part à l'éditeur. Le
    correcteur et le relecteur du palier 2 (`correctif`) passent par la même lecture.
    """
    evenements = _evenements(sortie)
    if _outils_recus(evenements) != set(outils):
        return INDISPONIBLE, None
    lu = next((e for e in reversed(evenements) if e.get("type") == "result"), None)
    if lu is None:
        return INDISPONIBLE, None
    if str(lu.get("subtype") or "").startswith("error_max"):
        return NON_CONFORME, None
    if lu.get("is_error") is not False:
        return INDISPONIBLE, None
    structure = lu.get("structured_output")
    verdict = lire_verdict(json.dumps(structure), modele) if isinstance(structure, dict) else None
    return (RECU, verdict) if verdict else (NON_CONFORME, None)


def bilan_agent(sortie: str) -> str:
    """PURE. Ce que le passage a fait, en chiffres seulement — le journal d'Actions se garde
    90 jours : ni un chemin lu, ni un mot du signalement."""
    evenements = _evenements(sortie)
    outils = _outils_recus(evenements)
    appels = sum(
        1
        for e in evenements
        if e.get("type") == "assistant"
        for b in ((e.get("message") or {}).get("content") or [])
        if isinstance(b, dict) and b.get("type") == "tool_use"
    )
    lu = next((e for e in reversed(evenements) if e.get("type") == "result"), {})
    cout = lu.get("total_cost_usd")
    return (
        f"{len(outils) if outils is not None else '?'} outil(s), {appels} appel(s) d'outil,"
        f" {lu.get('num_turns', '?')} tour(s), {len(lu.get('permission_denials') or [])} refus,"
        f" {f'{cout:.2f}' if isinstance(cout, (int, float)) else '?'} $"
    )


# ── Quand le robot passe, et ce qu'il fait ──────────────────────────────────


def a_trier(etiquettes: list[str], commentaires: list[Ecrit]) -> bool:
    """PURE. Le ticket attend-il le robot ? « À trier », ou une question à laquelle
    l'auteur vient de répondre (la dernière parole est sa réponse relayée)."""
    if ETIQUETTE_PERMANENTE not in etiquettes:
        return False
    if A_TRIER in etiquettes:
        return True
    dernier = commentaires[-1] if commentaires else None
    return (
        QUESTION_POSEE in etiquettes
        and dernier is not None
        and dernier.auteur == contrat.APP_DES_NOEUDS
        and dernier.corps.startswith(contrat.ENTETE_REPONSE)
    )


def a_retirer(etiquettes: list[str]) -> tuple[str, ...]:
    """PURE. Les étiquettes d'attente que le tri lève — celles que le ticket porte."""
    return tuple(e for e in (A_TRIER, QUESTION_POSEE) if e in etiquettes)


def questions_posees(commentaires: list[Ecrit]) -> int:
    """PURE. Les questions que le robot a déjà relayées à l'auteur de ce signalement."""
    return sum(
        1
        for c in commentaires
        if c.auteur == contrat.ROBOT_DE_TRI
        and (e := contrat.lire_entrant(c.corps)) is not None
        and e.type == contrat.QUESTION
    )


def commentaire_analyse(analyse: str, note: str = "") -> str:
    """PURE. L'analyse, en bloc averti : écrite par un agent qui a lu un texte d'utilisateur.
    `note` : une phrase du robot, fixe, après le bloc."""
    return "\n".join([ENTETE_ANALYSE, "", *contrat.en_bloc(analyse), *(["", note] if note else [])])


def planifier(
    verdict: Optional[Verdict], retirer: tuple[str, ...] = (A_TRIER,), questions: int = 0
) -> Plan:
    """PURE. Les gestes qu'un verdict reçu commande. `None` : non conforme, rien au dossier.
    `retirer` : les étiquettes d'attente du ticket (`a_retirer`) ; `questions` : celles déjà
    posées (`questions_posees`)."""
    if verdict is None:
        return Plan(commentaires=[ENTETE_ILLISIBLE], poser=A_EXAMINER, retirer=retirer)
    if verdict.cas == QUESTION and questions >= QUESTIONS_MAX:
        analyse = commentaire_analyse(verdict.analyse, ASSEZ_DE_QUESTIONS)
        return Plan(commentaires=[analyse], poser=A_EXAMINER, retirer=retirer)
    commentaires = [commentaire_analyse(verdict.analyse)]
    message = _message_au_dossier(verdict)
    if message is not None:
        commentaires.append(contrat.ecrire_entrant(message))
    clore = "not_planned" if verdict.cas == NON_REPRODUIT else None
    return Plan(commentaires=commentaires, poser=ETATS[verdict.cas], retirer=retirer, clore=clore)


def _message_au_dossier(verdict: Verdict) -> Optional[contrat.Entrant]:
    if verdict.cas == QUESTION:
        return contrat.Entrant(type=contrat.QUESTION, texte=verdict.message.strip())
    if verdict.cas == COPROPRIETE:
        return contrat.Entrant(type=contrat.RECLASSEMENT, categorie=verdict.categorie)
    if verdict.cas == NON_REPRODUIT:
        return contrat.Entrant(type=contrat.CLOTURE)
    return None

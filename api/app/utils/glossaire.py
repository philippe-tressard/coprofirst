"""Le glossaire unique du vocabulaire de copropriété, en français et en anglais (#3296).

## Pourquoi

Décision de Philippe du 09/12/2026 (#3291) : syndic, conseil syndical, AG, tantièmes,
PV, appel de fonds… n'ont pas d'équivalent anglais exact ; une table UNIQUE, tenue par
le serveur, sert le serveur, les apps iOS et Android et le site, pour que le même terme
ne soit jamais traduit de deux façons. La clé est un identifiant français
(`standards/11` §8) ; `fr` est le terme tel que l'interface l'écrit, `en` sa seule
traduction admise, `quoi` ce qu'il désigne, pour qui traduit.

Elle se publie dans `api/app/contrat/glossaire.json` (`contrat/glossaire`), joint à la
release, et se sert par `GET /glossaire`. Un terme ajouté ou reformulé est un ajout ; un
terme retiré s'annonce dans `contrat/glossaire.RETRAITS_TERMES`.

## Comment un terme anglais se choisit

Le site public était déjà bilingue (coprofirst-site, `traductions/en.json`) : ses termes
font foi, au compte des emplois (`standards/11` §8, « le terme le plus utilisé »).
Tranché le 09/12/2026 :

- conseil syndical → « co-owners' council » (une vingtaine d'emplois sur le site) ; le
  menu du front disait « Board space » (un emploi) pour l'Espace CS ;
- résidence → « residence » (le site) ; le menu du front disait « Building » ;
- règlement de copropriété → « co-ownership rules » ; le site abrégeait parfois en
  « Rules », qui reste un raccourci de la même notion, pas un second terme.

Les termes que ni le site ni le front n'avaient traduits (tantièmes, appel de fonds,
charges, parties communes…) sont posés ici, et ce lot les dit dans sa PR.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Terme:
    fr: str  #: tel que l'interface française l'écrit, en minuscule de phrase
    en: str  #: sa seule traduction anglaise admise
    quoi: str  #: ce qu'il désigne, en une ligne, pour qui traduit


#: Clé : l'identifiant français, stable — c'est lui que les apps et le site lisent.
TERMES: dict[str, Terme] = {
    # ── La copropriété et ses parties ──
    "copropriete": Terme(
        "copropriété", "co-owned building", "l'immeuble divisé en lots, et ses copropriétaires"
    ),
    "residence": Terme(
        "résidence", "residence", "la copropriété telle que ses habitants la nomment"
    ),
    "batiment": Terme("bâtiment", "block", "un bâtiment de la résidence (« Bât. A »)"),
    "lot": Terme("lot", "unit", "une partie privative et sa quote-part des parties communes"),
    "parties_communes": Terme(
        "parties communes", "common parts", "ce qui appartient à tous : hall, toiture, escaliers"
    ),
    "parties_privatives": Terme(
        "parties privatives", "private parts", "ce qui appartient à un seul copropriétaire"
    ),
    "tantiemes": Terme(
        "tantièmes", "unit entitlement", "la quote-part d'un lot, qui répartit charges et voix"
    ),
    "reglement_de_copropriete": Terme(
        "règlement de copropriété",
        "co-ownership rules",
        "l'acte qui fixe l'usage des parties et la répartition des charges",
    ),
    "carnet_d_entretien": Terme(
        "carnet d'entretien", "maintenance log", "le registre des contrats et travaux de l'immeuble"
    ),
    "diagnostics": Terme(
        "diagnostics", "surveys", "les diagnostics techniques obligatoires de l'immeuble"
    ),
    # ── Les personnes ──
    "coproprietaire": Terme("copropriétaire", "co-owner", "le propriétaire d'un lot"),
    "coproprietaire_occupant": Terme(
        "copropriétaire occupant", "owner-occupier", "le copropriétaire qui habite son lot"
    ),
    "bailleur": Terme("bailleur", "landlord", "le copropriétaire qui loue son lot"),
    "locataire": Terme("locataire", "tenant", "qui habite un lot sous bail"),
    "resident": Terme("résident", "resident", "qui habite la résidence, propriétaire ou non"),
    "mandataire": Terme(
        "mandataire", "letting agent", "l'agence ou le gestionnaire qui loue pour un bailleur"
    ),
    "aidant": Terme("aidant", "carer", "qui lit ce que reçoit une personne qu'il aide"),
    "syndic": Terme("syndic", "managing agent", "le gestionnaire mandaté par la copropriété"),
    "conseil_syndical": Terme(
        "conseil syndical",
        "co-owners' council",
        "les copropriétaires élus qui assistent et contrôlent le syndic",
    ),
    "cs": Terme("CS", "council", "l'abréviation de « conseil syndical »"),
    "prestataire": Terme(
        "prestataire", "contractor", "l'entreprise qui intervient dans l'immeuble"
    ),
    # ── La gouvernance ──
    "assemblee_generale": Terme(
        "assemblée générale", "general meeting", "la réunion des copropriétaires qui décide"
    ),
    "ag": Terme("AG", "general meeting", "l'abréviation d'« assemblée générale »"),
    "convocation": Terme(
        "convocation", "notice of meeting", "l'avis qui convoque à l'assemblée générale"
    ),
    "ordre_du_jour": Terme("ordre du jour", "agenda", "les questions soumises à l'assemblée"),
    "resolution": Terme("résolution", "resolution", "une décision soumise au vote de l'assemblée"),
    "proces_verbal": Terme(
        "procès-verbal", "minutes", "le compte rendu officiel d'une assemblée générale"
    ),
    "pv": Terme("PV", "minutes", "l'abréviation de « procès-verbal »"),
    "compte_rendu": Terme(
        "compte rendu", "minutes", "le relevé d'un point entre le conseil syndical et le syndic"
    ),
    "exercice": Terme("exercice", "financial year", "l'année comptable de la copropriété"),
    # ── L'argent ──
    "charges": Terme("charges", "service charges", "les dépenses communes réparties par lot"),
    "appel_de_fonds": Terme(
        "appel de fonds", "call for funds", "la demande de paiement que le syndic adresse"
    ),
    "budget_previsionnel": Terme(
        "budget prévisionnel", "forecast budget", "le budget voté pour l'exercice à venir"
    ),
    "fonds_de_travaux": Terme(
        "fonds de travaux", "works fund", "la réserve obligatoire pour les travaux futurs"
    ),
    # ── Ce que l'application suit ──
    "affaire": Terme(
        "affaire", "case", "un sujet suivi de bout en bout : panne, sinistre, dossier"
    ),
    "badge": Terme("badge", "fob", "un badge ou une télécommande d'accès"),
    "affiche_de_hall": Terme("affiche de hall", "lobby notice", "l'avis imprimé pour le hall"),
}

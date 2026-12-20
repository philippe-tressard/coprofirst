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

## Le glossaire v2 (#3344, relecture terminologique externe du 11/12/2026)

Ligne directrice : fidélité au droit français sans calquer la copropriété britannique
(leasehold, commonhold), anglais britannique naturel, un terme court à l'écran et une
explication quand la notion française est particulière. Six termes changent (affiche de
hall, budget prévisionnel, diagnostics, tantièmes, CS, badge), treize notions s'ajoutent.

Trois champs FACULTATIFS s'ajoutent au contrat, publiés seulement quand ils existent (une
app qui ne les connaît pas lit le reste à l'identique) :

- `court` — la seule forme courte admise sur un petit écran (montre, onglet) : AG →
  « Meeting », jamais « GM ». Elle n'est jamais l'homonyme d'une institution britannique
  (`INSTITUTIONS_BRITANNIQUES` : « council » désigne la mairie) ;
- `note` — la note juridique, pour qui traduit : ce que le terme anglais ne dit pas ;
- `retirees` — les traductions écartées, refusées dans tout texte anglais par les contrôles
  (`npm run lint:catalogue`, `tests/aides_glossaire.py`) : « council » seul, « fob » seul,
  « lobby »… Une forme retirée se lit hors des traductions admises : « co-owners' council »
  ne la contient pas.

Un même mot français peut porter deux notions (« mandataire » : l'agence qui loue, ou le
porteur d'un pouvoir en AG ; « compte rendu » : d'une réunion, ou d'une tâche planifiée) :
deux entrées, même `fr`, et le texte anglais emploie l'une de leurs traductions.

## Les notions tranchées hors de la copropriété (#3368, 12/12/2026)

Les mots que Philippe a tranchés pour le produit — « gestionnaire du site » → « website
administrator » (#3358), panne, signalement, objet remis, titre, ordre, relecture, évolution
(#3362) — vivaient dans le seul catalogue du site ; les apps, qui jugent leurs traductions
au glossaire, les recopiaient. Ils entrent ici, pour la même raison que les termes de
copropriété : une table, servie à tous.

Un mot français qui porte deux notions se dit de deux façons, selon ce que le contrôle
peut tenir :

- deux entrées, même `fr`, quand les deux notions sont courantes (« titre » : le titre
  d'une affaire, « title », ou d'une affiche, « heading » ; « relecture ») — le texte
  anglais emploie l'une des deux ;
- une entrée seule, quand l'autre emploi est rare et que l'admettre désarmerait le
  contrôle (« objet » → « handover item » : admettre « item » laisserait passer « Item
  added » pour un objet remis) — l'autre emploi se déclare hors notion, clé par clé
  (`front/scripts/catalogue-hors-notion.mjs`, `tests/test_messages_api.py`).

Aucune traduction de #3362 n'est `retirees` : chaque ancien mot sert encore l'autre notion
(« breakdown » la répartition, « order » la commande, « report » le rapport…). Une
variable `{nom}` n'est pas un mot : les contrôles la sautent (« {objet} créée »).
"""

from __future__ import annotations

from dataclasses import dataclass

#: Ce qu'une forme courte ne peut pas être : l'homonyme d'une institution britannique.
INSTITUTIONS_BRITANNIQUES = frozenset({"council", "parliament", "assembly", "cabinet", "commons"})


@dataclass(frozen=True)
class Terme:
    fr: str  #: tel que l'interface française l'écrit, en minuscule de phrase
    en: str  #: sa traduction anglaise
    quoi: str  #: ce qu'il désigne, en une ligne, pour qui traduit
    court: str | None = None  #: la forme courte admise sur un petit écran (#3344)
    note: str | None = None  #: la note juridique, facultative (#3344)
    retirees: tuple[str, ...] = ()  #: les traductions écartées, refusées partout (#3344)


#: Clé : l'identifiant français, stable — c'est lui que les apps et le site lisent.
TERMES: dict[str, Terme] = {
    # ── La copropriété et ses parties ──
    "copropriete": Terme(
        "copropriété",
        "co-owned building",
        "l'immeuble divisé en lots, et ses copropriétaires",
        note="le régime juridique se dit « co-ownership » ; jamais « condominium »",
    ),
    "syndicat_des_coproprietaires": Terme(
        "syndicat des copropriétaires",
        "co-owners' legal entity",
        "la collectivité des copropriétaires, dotée de la personnalité morale",
        note="plutôt expliqué que traduit : il n'a pas d'équivalent britannique",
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
        "tantièmes",
        "co-ownership shares",
        "la part d'un lot dans les parties communes, qui répartit charges et voix",
        court="shares",
        note="« unit entitlement » vient du droit australien (strata) : écarté",
        retirees=("unit entitlement",),
    ),
    "quote_part": Terme(
        "quote-part",
        "proportionate share",
        "la part d'une dépense ou d'un droit qui revient à un lot",
        note="à distinguer des tantièmes, qui la fondent",
    ),
    "reglement_de_copropriete": Terme(
        "règlement de copropriété",
        "co-ownership rules",
        "l'acte qui fixe l'usage des parties et la répartition des charges",
        retirees=("co-ownership regulations",),
    ),
    "carnet_d_entretien": Terme(
        "carnet d'entretien", "maintenance log", "le registre des contrats et travaux de l'immeuble"
    ),
    "diagnostics": Terme(
        "diagnostics",
        "property reports",
        "les diagnostics techniques obligatoires de l'immeuble",
        note="« survey » désigne aussi un questionnaire : écarté",
        retirees=("survey",),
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
    "mandataire_en_ag": Terme(
        "mandataire",
        "proxy holder",
        "qui porte le pouvoir d'un copropriétaire à l'assemblée générale",
    ),
    "pouvoir": Terme(
        "pouvoir",
        "proxy form",
        "le document par lequel un copropriétaire se fait représenter en assemblée générale",
        note="le nom (la procuration), jamais le verbe",
    ),
    "aidant": Terme("aidant", "carer", "qui lit ce que reçoit une personne qu'il aide"),
    "personne_exterieure": Terme(
        "personne extérieure",
        "outside person",
        "qui a en main un badge du lot sans avoir de compte : infirmier, proche, artisan",
        note="« aidant » est le compte d'une délégation : écarté (#3777)",
    ),
    "syndic": Terme("syndic", "managing agent", "le gestionnaire mandaté par la copropriété"),
    "conseil_syndical": Terme(
        "conseil syndical",
        "co-owners' council",
        "les copropriétaires élus qui assistent et contrôlent le syndic",
    ),
    "cs": Terme(
        "CS",
        "co-owners' council",
        "l'abréviation de « conseil syndical »",
        note="« council » seul désigne au Royaume-Uni la collectivité locale : contresens",
        retirees=("council",),
    ),
    "prestataire": Terme(
        "prestataire", "contractor", "l'entreprise qui intervient dans l'immeuble"
    ),
    # ── La gouvernance ──
    "assemblee_generale": Terme(
        "assemblée générale", "general meeting", "la réunion des copropriétaires qui décide"
    ),
    "ag": Terme(
        "AG",
        "general meeting",
        "l'abréviation d'« assemblée générale »",
        court="Meeting",
        note="« AGM » ne désigne que l'assemblée annuelle",
        retirees=("GM", "AGM"),
    ),
    "convocation": Terme(
        "convocation", "notice of meeting", "l'avis qui convoque à l'assemblée générale"
    ),
    "ordre_du_jour": Terme("ordre du jour", "agenda", "les questions soumises à l'assemblée"),
    "resolution": Terme("résolution", "resolution", "une décision soumise au vote de l'assemblée"),
    "majorite_article_24": Terme(
        "majorité de l'article 24",
        "simple majority (Article 24)",
        "la majorité des voix exprimées des présents et représentés",
        note="la référence à l'article de la loi de 1965 se garde",
    ),
    "majorite_article_25": Terme(
        "majorité de l'article 25",
        "absolute majority (Article 25)",
        "la majorité des voix de tous les copropriétaires",
        note="la référence à l'article de la loi de 1965 se garde",
    ),
    "majorite_article_26": Terme(
        "majorité de l'article 26",
        "double majority (Article 26)",
        "la majorité des membres représentant les deux tiers des voix",
        note="la référence à l'article de la loi de 1965 se garde",
    ),
    "proces_verbal": Terme(
        "procès-verbal", "minutes", "le compte rendu officiel d'une assemblée générale"
    ),
    "pv": Terme("PV", "minutes", "l'abréviation de « procès-verbal »"),
    "compte_rendu": Terme(
        "compte rendu",
        "minutes",
        "le relevé d'un point entre le conseil syndical et le syndic",
        note="précisé selon le contexte (« meeting minutes ») ; une tâche planifiée rend un "
        "« run report »",
    ),
    "compte_rendu_d_execution": Terme(
        "compte rendu",
        "run report",
        "ce qu'une tâche planifiée rend de son exécution (#3342)",
        court="report",
        retirees=("minutes of its run",),
    ),
    "exercice": Terme("exercice", "financial year", "l'année comptable de la copropriété"),
    "mise_en_concurrence": Terme(
        "mise en concurrence",
        "competitive tendering",
        "la comparaison obligatoire de plusieurs devis ou contrats",
    ),
    # ── L'argent ──
    "charges": Terme("charges", "service charges", "les dépenses communes réparties par lot"),
    "charges_generales": Terme(
        "charges générales",
        "general charges",
        "les charges de conservation et d'administration, réparties selon les tantièmes",
    ),
    "charges_speciales": Terme(
        "charges spéciales",
        "specific charges",
        "les charges d'un service ou d'un équipement, réparties selon l'utilité",
    ),
    "cle_de_repartition": Terme(
        "clé de répartition",
        "apportionment key",
        "la règle qui répartit une catégorie de charges entre les lots",
    ),
    "appel_de_fonds": Terme(
        "appel de fonds", "call for funds", "la demande de paiement que le syndic adresse"
    ),
    "appel_de_charges": Terme(
        "appel de charges",
        "service charge demand",
        "l'appel de fonds qui porte sur les charges",
        note="réservé aux appels qui portent sur les charges",
    ),
    "budget_previsionnel": Terme(
        "budget prévisionnel",
        "annual budget",
        "le budget voté pour l'exercice à venir",
        retirees=("forecast budget",),
    ),
    "fonds_de_travaux": Terme(
        "fonds de travaux", "works fund", "la réserve obligatoire pour les travaux futurs"
    ),
    "fonds_de_reserve": Terme(
        "fonds de réserve",
        "reserve fund",
        "une réserve votée par l'assemblée, hors fonds de travaux",
        note="à distinguer du fonds de travaux, obligatoire",
    ),
    # ── Ce que l'application suit ──
    #  La CLÉ reste « affaire » (les apps et le site la lisent) ; le mot d'écran est
    #  « dossier » depuis le 16/12/2026 (#3643) — « affaire » portait des sens parasites.
    "affaire": Terme(
        "dossier", "case", "un sujet suivi de bout en bout : panne, sinistre, travaux"
    ),
    "badge": Terme(
        "badge",
        "access fob",
        "un badge d'accès (Vigik)",
        note="« access » le distingue des télécommandes",
        retirees=("fob",),
    ),
    "telecommande_de_portail": Terme(
        "télécommande de portail", "gate remote", "la télécommande qui ouvre un portail"
    ),
    "telecommande_de_parking": Terme(
        "télécommande de parking",
        "car park remote",
        "la télécommande qui ouvre le parking",
        retirees=("parking remote",),
    ),
    "affiche_de_hall": Terme(
        "affiche de hall",
        "hall notice",
        "l'avis imprimé pour le hall",
        note="la rubrique se dit « Hall notices » ; le panneau d'affichage, « noticeboard »",
        retirees=("lobby",),
    ),
    # ── Les notions tranchées hors de la copropriété (#3358, #3362, #3368) ──
    "gestionnaire_du_site": Terme(
        "gestionnaire du site",
        "website administrator",
        "l'administrateur désigné qui reçoit ce que le site demande : comptes, bogues (#3358)",
        note="« site manager » est le chef de chantier",
    ),
    "chef_de_chantier": Terme(
        "chef de chantier", "site manager", "qui conduit un chantier pour l'entreprise (#3358)"
    ),
    "panne": Terme(
        "panne",
        "fault",
        "la catégorie de dossier : un équipement qui ne marche plus (#3362)",
        note="« breakdown » reste la répartition (« breakdown by access »)",
    ),
    "signalement": Terme(
        "signalement", "issue", "un contenu signalé au conseil syndical pour modération (#3362)"
    ),
    "signaler": Terme(
        "signaler",
        "report an issue",
        "signaler un contenu au conseil syndical pour modération (#3362)",
        note="un accès déclaré perdu se dit « report lost » : une autre notion",
    ),
    "objet_remis": Terme(
        "objet",
        "handover item",
        "l'objet remis au locataire : clé, badge, télécommande (#3362)",
        note="« objet » dit aussi l'objet d'un courriel (« subject »), d'une annonce "
        "(« item ») et « sans objet » (« not applicable ») : ces emplois se déclarent hors "
        "notion",
    ),
    "sans_objet": Terme(
        "sans objet",
        "not applicable",
        "la mention d'un champ ou d'un geste qui ne s'applique pas (#3368)",
        note="l'objet vide d'un courriel se dit « no subject » : une autre notion",
    ),
    "titre": Terme("titre", "title", "le titre d'un dossier, d'une annonce, d'une page"),
    "titre_de_rubrique": Terme(
        "titre",
        "heading",
        "le titre d'une consigne, d'une affiche de hall, d'une section de texte (#3362)",
        note="« title » désigne aussi la civilité",
    ),
    "ordre_d_affichage": Terme(
        "ordre",
        "position",
        "l'ordre d'affichage d'une entrée de menu, d'une liste réglable (#3362)",
        note="« order » est la commande (de badge, de télécommande)",
    ),
    "relecture": Terme("relecture", "review", "la relecture d'une transcription de procès-verbal"),
    "relecture_juridique": Terme(
        "relecture",
        "legal review",
        "la relecture déclarée des textes juridiques, Admin › Copropriété › Pages légales (#3362)",
    ),
    "evolution": Terme(
        "évolution",
        "update",
        "la catégorie du fil de la résidence, avec Équipement, Étude & travaux, Événement (#3362)",
        note="pas une demande de fonctionnalité (« feature request » : écarté)",
    ),
}

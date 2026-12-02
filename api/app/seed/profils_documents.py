"""Profils d'accès documentaire et catégories de documents.

Ces deux tables décident QUI voit QUOI dans la bibliothèque : un profil liste
les rôles autorisés, une catégorie s'y rattache. `visibility.document_visible`
les lit à chaque consultation — les modifier change des droits, pas un affichage.
"""

import json

#: Le libellé du profil sans restriction, et celui qu'il remplace (#1305) :
#: « Tous », comme partout (`LIBELLE_TOUS`) — un bailleur ou le syndic n'est pas
#: un résident. La migration 0226 les lit ici, jamais recopiés.
LIBELLE_TOUS = "Tous"
LIBELLE_TOUS_ANCIEN = "Tous les résidents"

#: Le profil des PV d'AG (#3255) : lu par la catégorie `pv_ag` ci-dessous et par la
#: migration 0356, jamais recopié.
PROFIL_PV_AG = "copropriétaires_cs_et_syndic"

PROFILS = [
    {
        "code": "résidence_tous",
        "libelle": LIBELLE_TOUS,
        "description": "Copropriétaires, bailleurs, locataires, syndic",
        #  ⚠️ `syndic` est un STATUT, pas un rôle — et c'est voulu :
        #  `document_visible` compare `roles ∪ {statut}` à cette liste, et le
        #  syndic ne porte aucun rôle de copropriétaire. C'est déjà ainsi que
        #  fonctionne `cs_syndic_uniquement` plus bas.
        #
        #  🔴 Il manquait, et le syndic ne voyait donc RIEN des catégories qui
        #  s'appuient sur ce profil — règlement de copropriété, fiche synthétique,
        #  plan. Un syndic qui ne peut pas relire ce qu'il produit est un défaut,
        #  pas une règle (29/08/2026). Les PV d'AG ont depuis leur profil propre,
        #  `PROFIL_PV_AG`, sans les locataires (#3255).
        #
        #  `_poser_les_absents` ne met à jour aucun profil déjà en place : un
        #  changement de profil existant passe par une migration.
        "roles_autorises": json.dumps(["propriétaire", "résident", "syndic"]),
        "require_cs": True,
    },
    {
        "code": "copropriétaires_et_cs",
        "libelle": "Copropriétaires et CS",
        "description": "Propriétaires uniquement — exclut les locataires",
        "roles_autorises": json.dumps(["propriétaire"]),
        "require_cs": True,
    },
    {
        #  Les PV d'AG (#3255, décision de Philippe du 02/12/2026) : l'arbitrage du
        #  29/08/2026 (`document_visible`) — « une AG doit être visible par tous les
        #  copropriétaires, syndic et CS » —, sans les locataires. Le syndic relit le
        #  PV qu'il rédige ; un PV nomme qui a voté contre, et le locataire n'est pas
        #  de l'assemblée. Posé sur les bases existantes par la migration 0356.
        "code": PROFIL_PV_AG,
        "libelle": "Copropriétaires, CS et syndic",
        "description": "Propriétaires et syndic + CS — exclut les locataires",
        "roles_autorises": json.dumps(["propriétaire", "syndic"]),
        "require_cs": True,
    },
    {
        "code": "cs_syndic_uniquement",
        "libelle": "CS et syndic uniquement",
        "description": "Conseil syndical, syndic et admin uniquement",
        "roles_autorises": json.dumps(["syndic"]),  # statut syndic ; CS bypassé en amont
        "require_cs": True,
    },
    {
        "code": "lot_occupants",
        "libelle": "Occupants du lot",
        "description": "Propriétaire + locataire actif du lot + CS + syndic",
        "roles_autorises": json.dumps(["propriétaire", "résident"]),
        "require_cs": True,
    },
    {
        "code": "lot_propriétaires",
        "libelle": "Propriétaires du lot",
        "description": "Propriétaire du lot uniquement + CS + syndic — exclut le locataire",
        "roles_autorises": json.dumps(["propriétaire"]),
        "require_cs": True,
    },
]

CATEGORIES = [
    ("reglement_copropriete", "Règlement de copropriété", "résidence_tous", "résidence", False),
    ("pv_ag", "PV d'Assemblée Générale", PROFIL_PV_AG, "bâtiment", True),
    ("fiche_synthetique", "Fiche synthétique annuelle", "résidence_tous", "résidence", False),
    ("plan_residence", "Plan de la résidence", "résidence_tous", "résidence", False),
    ("attestation_lot", "Attestation (lot)", "lot_occupants", "lot", True),
    ("diagnostic_lot", "Diagnostic", "copropriétaires_et_cs", "bâtiment", True),
    ("contrat_fournisseur", "Contrat fournisseur", "copropriétaires_et_cs", "bâtiment", True),
    ("contrat_assurance", "Contrat assurance", "copropriétaires_et_cs", "résidence", True),
    ("devis_travaux", "Devis travaux", "cs_syndic_uniquement", "bâtiment", True),
    ("document_interne_cs", "Document interne CS", "cs_syndic_uniquement", "résidence", False),
    #  Les fichiers du règlement que l'assistant interroge (11/10/2026). Le profil
    #  n'est qu'une source de protection pour la forme : l'ADMINISTRATION seule
    #  les lit et les dépose (`visibility.CATEGORIES_ADMIN_SEUL`), le conseil compris.
    (
        "texte_reglement",
        "Texte du règlement (assistant)",
        "cs_syndic_uniquement",
        "résidence",
        False,
    ),
    #  Les décisions d'AG transcrites — résolutions seules — que l'assistant lit
    #  après le règlement (29/10/2026). Même réserve : un PV nomme qui a voté contre.
    (
        "texte_decisions_ag",
        "Décisions d'AG (assistant)",
        "cs_syndic_uniquement",
        "résidence",
        False,
    ),
]

"""
Règles de visibilité centralisées — source de vérité unique.

⚠️ **La règle reste unique** : elle a seulement cessé de tenir dans un seul fichier
(#547, 20/08/2026). Le paquet expose la même surface qu'avant — `from
app.utils.visibility import …` ne change pas d'une ligne pour ses seize importateurs.

Le découpage suit une couture réelle, pas la ligne où le compteur a dépassé :
`socle` porte les deux primitives que tout le reste compose (géographie et public
visé), `objets` les règles par entité, `documents` l'algorithme d'accès en cinq
étapes — le seul qui interroge la base, et le seul adossé à un modèle de profil
d'accès. Chaque fragment renvoie ici au lieu de redire ce paragraphe (#1564).

Toute logique de filtrage par rôle/périmètre/profil doit passer par ce module.
Ne jamais dupliquer ces règles dans les routers.

## Ce qu'un rôle lit : trois lieux, jamais une phrase par rôle (#3549)

Cet en-tête résumait les droits d'un rôle en une ligne, et deux de ses lignes étaient
fausses : « Syndic : lecture seule sur tout », quand les routes refusent au syndic la
plupart des lectures du conseil ; un filtrage du mandataire dans un module qui n'existait
plus. Ce qu'un compte lit se décide, dans l'ordre :

  1. par la ROUTE, à la dépendance qu'elle prend (`auth/deps.require_cs_or_admin`,
     `auth/deps.require_proprietaire`, `auth/deps.require_admin`…) : un refus en 401 ou
     403 avant toute question de visibilité ; `tests/test_autorisation.py` relève ce que
     chaque route montée prend, et aucune route réservée n'admet un compte externe
     (🔒 `tests/test_externes_routes_reservees.py`) ;
  2. par le PRÉDICAT, quand une route ouverte à plusieurs publics départage
     (`auth/deps.est_moderateur`, `auth/deps.exiger_non_externe`) ;
  3. ici, pour ce qui reste visible d'une liste ou d'un objet une fois la route ouverte.
     Le conseil et l'administration sortent d'abord de chaque règle
     (`auth/deps.est_moderateur`), sauf l'exception que la règle écrit elle-même.

Le syndic, le mandataire et l'aidant ont le rôle `externe`
(`utils/roles_du_statut.STATUTS_EXTERNES`) : ils consultent, et la dépendance de chaque
route dit quoi ; l'aidant lit en plus ce que lit la personne qu'il aide
(`utils/delegations_actives`). Le statut du syndic ouvre en plus les documents de son profil
(`utils/visibility/documents.profil_admet`) et les comptes rendus validés du conseil, au
fil et dans les affaires qu'il lit (`utils/lecteurs_du_conseil.lit_les_points_conseil`) ;
la Communauté n'ouvre que les Avis au syndic et au mandataire
(`utils/communaute.STATUTS_AVIS_SEUL`).

Une exception déclarée aux catégories réservées à l'administration
(`documents.CATEGORIES_ADMIN_SEUL`) : la lecture IA de l'état descriptif. Le conseil
la lance (`routers/lots_etat_descriptif.lire_le_reglement`) et lit ce qu'elle extrait
du règlement — lots, nature, tantièmes, page source —, jamais le texte lui-même ni un
nom de personne. Décision de Philippe du 14/12/2026 ; 🔒
`tests/test_etat_descriptif_sans_nom.py` refuse un champ de nom dans la réponse.

Règles métier appliquées ici :
  - Périmètre géographique : un nœud à portée globale (ou dont un ancêtre l'est) est
      visible par tous les résidents ; sinon, visible si le bâtiment du nœud — ou de
      son plus proche ancêtre qui en porte un — est celui de l'utilisateur.
      La liste des périmètres transverses n'est plus écrite ici : elle était en trois
      exemplaires (ici, `flux/evenements.py`, et le tableau de bord côté front) et
      c'est désormais le drapeau `portee_globale` de la table `perimetre`.
  - public_cible : résidents = tous ; copropriétaires = statut copropriétaire_* ;
      copropriétaires_occupants = copropriétaire_résident uniquement ; bailleurs =
      copropriétaire_bailleur uniquement ; locataires = statut locataire uniquement ;
      conseil_syndical = CS/admin uniquement.
      Si public_cible contient une valeur non reconnue ou non correspondante → non visible.
  - AG (événements) : visible uniquement par propriétaires, CS et admins.
  - Sondages : MÊME règle que les publications — perimetre_cible + public_cible.
      Ils ciblaient par `batiments_ids` + `profils_autorises`, seuls de tout le
      site : une deuxième règle d'accès à maintenir, et un écran qui ne savait
      cibler ni le parking, ni l'AFUL, ni un espace. Unifié le 16/08/2026.
"""

#  🔴 La surface publique NE BOUGE PAS. Seize modules et huit tests écrivent
#  `from app.utils.visibility import …` ; un découpage qui casse ses importateurs
#  n'est pas un découpage, c'est un déménagement à leurs frais.
from .socle import (
    CODES_PUBLIC_CIBLE,
    LIBELLES_PUBLIC_CIBLE,
    cible_visible,
    concerne,
    perimetre_visible,
    public_cible_visible,
    reserve_au_conseil,
)
from .objets import (
    adresse_de_contact,
    annonce_visible,
    ciblage_hors_du_hall,
    contenu_hors_du_groupe,
    sondage_hors_du_groupe,
    evenement_visible,
    hors_du_hall,
    idee_visible,
    actualite_visible,
    resultats_sondage_visibles,
    sondage_accessible,
    sondage_clos,
    reservee_au_conseil,
    ticket_visible,
)
from .documents import (
    CATEGORIES_ADMIN_SEUL,
    document_visible,
    franchit_la_reserve,
    lu_par_le_conseil,
    peut_ecrire_dans,
    profil_admet,
    reserve_a_l_admin,
)
from .contrats import notes_du_contrat
from .personne_exterieure import lecteur_des_fiches
from .tantiemes import LIENS_QUI_LISENT_LES_TANTIEMES, lit_les_tantiemes
from .trace_droits import trace_droits, trace_lecture_par_defaut
from .noms_proteges import (
    EXCLUSIONS_CIVILITE,
    JETON_NOM_MASQUE,
    MIN_LETTRES,
    MasqueNoms,
    reserve_lue_par,
)
from .fichiers import (
    DOSSIERS_SERVIS,
    PORTEURS,
    TOUTE_SESSION,
    Porteur,
    exiger_fichier_lisible,
    fichier_lisible,
    message_lisible,
    pieces_admises,
    porteurs_du_fichier,
)
from .defauts_affaire import (
    CODES_COPROPRIETAIRES,
    CONCERNE,
    DEFAUT_INCONNU,
    DEFAUT_PAR_CATEGORIE,
    defauts_de_nature,
    destinataires_par_defaut,
    lus_dans_toute_la_residence,
)

#  ⚠️ Cette liste ne se tient pas à la main : `test_visibilite_surface.py` la
#  compare aux noms publics RÉELLEMENT définis par les trois fragments, et échoue
#  si l'un manque. Le premier jet en avait oublié un — `CODES_PUBLIC_CIBLE`, une
#  constante et non une fonction — et la suite de tests ne démarrait plus.
__all__ = [
    "perimetre_visible",
    #  « Ce contenu me concerne-t-il ? » — le cœur de `perimetre_visible`, lu
    #  aussi par la pastille « Ce qui me concerne » des listes (#2215).
    "concerne",
    #  La règle des deux axes (périmètre puis public cible), composée par la
    #  publication, le sondage, la petite annonce et l'idée. Ce n'est pas une
    #  primitive de plus : c'est leur écriture UNIQUE, depuis le 06/09 (#782).
    "cible_visible",
    "CODES_PUBLIC_CIBLE",
    "LIBELLES_PUBLIC_CIBLE",
    "public_cible_visible",
    "reserve_au_conseil",
    "annonce_visible",
    "adresse_de_contact",
    "idee_visible",
    "actualite_visible",
    "sondage_clos",
    "resultats_sondage_visibles",
    "sondage_accessible",
    "evenement_visible",
    "ticket_visible",
    "CODES_COPROPRIETAIRES",
    "CONCERNE",
    "DEFAUT_INCONNU",
    "DEFAUT_PAR_CATEGORIE",
    "defauts_de_nature",
    "destinataires_par_defaut",
    "lus_dans_toute_la_residence",
    "reservee_au_conseil",
    "hors_du_hall",
    #  Un objet ciblé (sondage, annonce, idée) fermé à l'écran du hall (#3160).
    "ciblage_hors_du_hall",
    "contenu_hors_du_groupe",
    "sondage_hors_du_groupe",
    "CATEGORIES_ADMIN_SEUL",
    "document_visible",
    "franchit_la_reserve",
    "lu_par_le_conseil",
    "peut_ecrire_dans",
    #  Une citation ne montre un nom protégé qu'à l'administrateur (14/12/2026).
    "EXCLUSIONS_CIVILITE",
    "JETON_NOM_MASQUE",
    "MIN_LETTRES",
    "MasqueNoms",
    "reserve_lue_par",
    "profil_admet",
    "reserve_a_l_admin",
    #  Les notes d'un contrat : à qui lit le contrat.
    "notes_du_contrat",
    #  Les tantièmes d'un lot : selon la nature du lien.
    "LIENS_QUI_LISENT_LES_TANTIEMES",
    "lecteur_des_fiches",
    "lit_les_tantiemes",
    "trace_droits",
    #  Le droit de lire un fichier servi en direct : celui de son porteur (#2154).
    "DOSSIERS_SERVIS",
    "PORTEURS",
    "TOUTE_SESSION",
    "Porteur",
    "exiger_fichier_lisible",
    "fichier_lisible",
    "message_lisible",
    #  Citer un fichier exige de le lire (#4235).
    "pieces_admises",
    "porteurs_du_fichier",
    "trace_lecture_par_defaut",
]

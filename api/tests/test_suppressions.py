"""Chaque route `DELETE` est rangée dans une catégorie déclarée (#3433, `api-scaffold` §4).

La consigne disait « suppression physique réservée à `require_admin` » ; le 13/12/2026,
44 routes `DELETE` étaient montées et 12 seulement passaient par l'administration. La
plupart sont voulues — retirer son appareil, sa notification, sa réponse —, mais la règle
écrite ne disait plus quelle 45ᵉ route serait une faute. Rangement validé le 13/12/2026
par la coordination des sessions, au mandat de Philippe : il codifie le comportement servi
sans en changer aucun — quatre catégories, et chaque route en a une.

- `administration` : `require_admin` ou `require_operateur` — l'irréversible sur ce que
  la copropriété partage (un compte, une affaire, un badge, une entrée du fil) ;
- `gestion_du_conseil` : `require_cs_or_admin`, ou une route qui refuse par
  `exiger_moderateur` — les objets de gestion que le conseil tient (document, FAQ,
  relevé, rattachement…), nommés ci-dessous un par un ;
- `titulaire` : ce qui n'appartient qu'à son titulaire, que personne d'autre ne lit
  (son appareil, sa notification, ses mesures) — un droit de la personne ;
- `auteur` : ce que l'auteur a publié et retire lui-même (sa réponse, son message).

Le registre se vérifie dans les deux sens : une route neuve hors registre échoue, une
entrée qui ne désigne plus une route montée aussi. Une catégorie doit aussi être tenue par
ce que la route prend : une route `administration` qui ne prendrait plus `require_admin`
serait une route ouverte sous une étiquette fausse.

Trois routes suppriment aussi ce que d'autres ont écrit : la petite annonce (avec ses
réponses) et le sondage (avec les votes et les commentaires), par leur auteur, et l'idée
(avec ses votes et ses réponses), par le conseil. C'est décidé : Philippe a gardé
l'effacement en cascade le 13/12/2026 (#3487, « oui pour suppression »). Une réponse ou un commentaire se retire par son
auteur, ou par le conseil qui modère (`peut_commenter`) : c'est le geste de modération
existant, déclaré tel quel.
"""

from __future__ import annotations

import inspect

from app.auth import deps
from app.main import app
from tests.aides_sources import operations_montees

ADMINISTRATION, CONSEIL, TITULAIRE, AUTEUR = (
    "administration",
    "gestion_du_conseil",
    "titulaire",
    "auteur",
)

#: Ce que chaque catégorie exige de la route : une de ces dépendances, ou ce refus écrit.
DEPENDANCES = {
    ADMINISTRATION: {deps.require_admin, deps.require_operateur},
    CONSEIL: {deps.require_cs_or_admin},
}
REFUS_DU_CONSEIL = "exiger_moderateur("

#: L'auteur — ou l'administrateur — supprime l'objet, et avec lui ce que d'autres y ont écrit.
_AVEC_CE_QUE_D_AUTRES_ONT_ECRIT = (
    "emporte les réponses, votes ou commentaires des autres — décidé le 13/12/2026 (#3487)"
)
#: `peut_commenter` : l'auteur, ou le conseil et l'administration, qui modèrent.
_OU_LE_CONSEIL = "l'auteur, ou le conseil qui modère (`peut_commenter`)"

#: Chemin de la route `DELETE` → (catégorie, ce qu'elle retire).
SUPPRESSIONS: dict[str, tuple[str, str]] = {
    "/acces/admin/imports-vigik/{import_id}": (ADMINISTRATION, "une ligne d'import Vigik"),
    "/acces/admin/imports/{import_id}": (ADMINISTRATION, "une ligne d'import des télécommandes"),
    "/acces/admin/{type_cle}/{objet_id}": (ADMINISTRATION, "un badge du parc"),
    "/acces/demandes/{demande_id}": (
        ADMINISTRATION,
        "la demande de badge d'une personne sans compte, qui demande l'effacement (#4404)",
    ),
    "/acces/{type_cle}/{objet_id}/personne-exterieure": (
        TITULAIRE,
        "la fiche de la personne extérieure qui rend le badge — le copropriétaire du lot, "
        "ou le conseil (#3777)",
    ),
    "/admin/departs/{compte_id}/garde": (
        CONSEIL,
        "la décision du conseil de garder ouvert le compte d'une personne partie (#4132)",
    ),
    "/admin/user-lots/{user_lot_id}": (CONSEIL, "le rattachement d'un compte à un lot"),
    "/admin/utilisateurs/{user_id}": (ADMINISTRATION, "un compte (`utils/suppression_compte`)"),
    "/annonces-hall/{annonce_id}": (ADMINISTRATION, "une affiche de hall"),
    "/annonces/{annonce_id}": (AUTEUR, f"sa petite annonce ; {_AVEC_CE_QUE_D_AUTRES_ONT_ECRIT}"),
    "/annonces/{annonce_id}/photo": (AUTEUR, "la photo de son annonce, par son auteur seul"),
    "/annonces/{cible_id}/reponses/{rep_id}": (
        AUTEUR,
        f"sa réponse à une annonce ; {_OU_LE_CONSEIL}",
    ),
    "/appareils/{abonnement}": (TITULAIRE, "son abonnement aux notifications push"),
    "/auth/demande-suppression": (TITULAIRE, "sa demande d'effacement, qu'il retire"),
    "/auth/me/telemetrie": (TITULAIRE, "ses mesures d'audience (droit d'effacement)"),
    "/auth/passkeys/{passkey_id}": (TITULAIRE, "sa passkey, qui ne connecte plus (#3775)"),
    "/auth/identites/{identite_id}": (TITULAIRE, "son lien à Google ou Apple (#3775)"),
    "/avis/{avis_id}": (AUTEUR, "son avis, aux Archives seulement — l'auteur ou l'administrateur"),
    "/bailleur/baux/{bail_id}": (CONSEIL, "un bail et les objets remis avec lui"),
    "/bailleur/baux/{bail_id}/objets/{obj_id}": (AUTEUR, "un objet que le bailleur a déclaré"),
    "/config/logo": (ADMINISTRATION, "le logo du site, un réglage"),
    "/diagnostics/rapports/{rapport_id}": (CONSEIL, "un rapport de diagnostic"),
    "/diagnostics/rapports/{rapport_id}/fichier": (CONSEIL, "le fichier d'un rapport"),
    "/documents/{doc_id}": (CONSEIL, "un document — il délie son contrat (#546)"),
    "/documents/{doc_id}/fichier": (CONSEIL, "le fichier d'un document"),
    "/ecrans/{ecran_id}": (CONSEIL, "un écran de hall — route coupée, elle répond 404 (#3183)"),
    "/equipements/{equipement_id}": (ADMINISTRATION, "un équipement de la liste"),
    "/faq/{item_id}": (CONSEIL, "une entrée de la FAQ"),
    "/flux/{item_id}": (ADMINISTRATION, "un élément du fil, masqué — rien n'est effacé"),
    "/idees/{cible_id}/reponses/{rep_id}": (AUTEUR, f"sa réponse à une idée ; {_OU_LE_CONSEIL}"),
    "/idees/{idee_id}": (CONSEIL, f"une idée (modération) ; {_AVEC_CE_QUE_D_AUTRES_ONT_ECRIT}"),
    "/lots/admin/{lot_id}/perimetres/{perimetre_id}/{relation}": (
        CONSEIL,
        "le rattachement d'un lot à un périmètre",
    ),
    "/materiel/{objet_id}": (
        ADMINISTRATION,
        "une clé ou un matériel de la copropriété, aux Archives seulement (#4362)",
    ),
    "/masquages/{auteur_id}": (TITULAIRE, "son masquage d'un auteur"),
    "/montres/{montre_id}": (TITULAIRE, "sa montre appairée"),
    "/notifications/{notif_id}": (TITULAIRE, "sa notification"),
    "/perimetres/{perimetre_id}": (ADMINISTRATION, "un périmètre du patrimoine"),
    "/plan/niveaux/{niveau_id}": (ADMINISTRATION, "un niveau du plan des lots et ses zones"),
    "/points-conseil/{point_id}": (CONSEIL, "un point de réunion du conseil, abandonné"),
    "/prestataires/compteurs-config/{cfg_id}": (
        CONSEIL,
        "un compteur, désactivé — rien n'est effacé",
    ),
    "/prestataires/notations/{n_id}": (CONSEIL, "une notation de prestataire"),
    "/prestataires/releves/{r_id}": (CONSEIL, "un relevé de compteur"),
    "/reglement/questions/{question_id}": (AUTEUR, "sa question — l'auteur ou l'administration"),
    "/reglement/transcriptions/{transcription_id}": (
        ADMINISTRATION,
        "une transcription du règlement, rejetée",
    ),
    "/regles-residence/{regle_id}": (CONSEIL, "une règle de la résidence"),
    "/sondages/{sondage_id}": (AUTEUR, f"son sondage ; {_AVEC_CE_QUE_D_AUTRES_ONT_ECRIT}"),
    "/sondages/{sondage_id}/commentaires/{commentaire_id}": (
        AUTEUR,
        f"son commentaire ; {_OU_LE_CONSEIL}",
    ),
    "/televisions/{television_id}": (TITULAIRE, "sa télévision appairée"),
    "/tickets/{ticket_id}": (ADMINISTRATION, "une affaire"),
    "/tickets/{ticket_id}/evolutions/{evol_id}": (
        ADMINISTRATION,
        "une entrée du fil (arbitré le 18/08/2026, `utils/evolutions`)",
    ),
    "/tickets/{ticket_id}/messages/{msg_id}": (AUTEUR, "son message dans une affaire"),
    "/tickets/{ticket_id}/synthese": (CONSEIL, "la synthèse d'une affaire"),
    "/uploads/avatar": (TITULAIRE, "sa photo de profil (#4351)"),
}

PLANCHER = 40


def suppressions_montees() -> dict[str, tuple[set, str]]:
    """Chemin → (dépendances prises, source de l'endpoint), pour chaque `DELETE` monté."""
    montees = {}
    for methode, chemin, route in operations_montees(app):
        if methode == "DELETE":
            prises = {d.call for d in route.dependant.dependencies}
            montees[chemin] = (prises, inspect.getsource(inspect.unwrap(route.endpoint)))
    return montees


def ecarts(montees: dict[str, tuple[set, str]], registre: dict[str, tuple[str, str]]) -> list:
    """Ce qui ne va pas, dans les deux sens et pour chaque catégorie. PURE."""
    fautes = [f"{c} : route DELETE hors registre" for c in sorted(set(montees) - set(registre))]
    fautes += [f"{c} : plus montée" for c in sorted(set(registre) - set(montees))]
    gestion = DEPENDANCES[ADMINISTRATION] | DEPENDANCES[CONSEIL]
    for chemin in sorted(set(montees) & set(registre)):
        prises, source = montees[chemin]
        categorie = registre[chemin][0]
        if categorie == ADMINISTRATION and not prises & DEPENDANCES[ADMINISTRATION]:
            fautes.append(f"{chemin} : « administration » sans `require_admin`")
        elif categorie == CONSEIL and not (
            prises & DEPENDANCES[CONSEIL] or REFUS_DU_CONSEIL in source
        ):
            fautes.append(f"{chemin} : « gestion du conseil » sans `require_cs_or_admin`")
        elif categorie in (TITULAIRE, AUTEUR) and prises & gestion:
            fautes.append(f"{chemin} : « {categorie} », mais réservée à la gestion")
        elif categorie not in (ADMINISTRATION, CONSEIL, TITULAIRE, AUTEUR):
            fautes.append(f"{chemin} : catégorie inconnue « {categorie} »")
    return fautes


def test_chaque_suppression_a_sa_categorie():
    montees = suppressions_montees()
    assert len(montees) >= PLANCHER, f"{len(montees)} route(s) DELETE : la portée a rétréci"
    fautes = ecarts(montees, SUPPRESSIONS)
    assert not fautes, (
        "Ranger chaque route DELETE dans `SUPPRESSIONS` (#3433) — ce que d'autres lisent ne se "
        "supprime que par l'administration ou s'archive (`utils/archivage`) :\n"
        + "\n".join(f"  • {f}" for f in fautes)
    )


def test_le_controle_refuse_une_route_neuve_et_une_etiquette_fausse():
    admin, ouvert = {deps.require_admin}, {deps.get_current_user}
    montees = {
        "/a": (admin, "def f(): ..."),
        "/b": (ouvert, "def g(): ..."),
        "/c": (ouvert, "def h():\n    exiger_moderateur(user, 'x')"),
        "/neuve": (ouvert, "def k(): ..."),
    }
    registre = {
        "/a": (AUTEUR, "réservée à la gestion"),
        "/b": (ADMINISTRATION, "ouverte"),
        "/c": (CONSEIL, "refus écrit"),
        "/disparue": (TITULAIRE, "x"),
    }
    assert ecarts(montees, registre) == [
        "/neuve : route DELETE hors registre",
        "/disparue : plus montée",
        "/a : « auteur », mais réservée à la gestion",
        "/b : « administration » sans `require_admin`",
    ]

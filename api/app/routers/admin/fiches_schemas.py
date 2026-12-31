"""La fiche d'une personne ou d'un lot, telle que le conseil syndical la lit (#3780).

Un dossier : tout ce que l'application sait d'une personne ou d'un bien, déplié dans un
ordre fixe. Ces schémas ne RECOPIENT aucune lecture existante — ils en composent :
`LotRead` (le lot et sa désignation), `BailOut` (un bail et les objets remis),
`AccesAdminOut` (un badge tel que le conseil le voit, commentaire compris),
`DelegationRead`, `Constat`.

## Ce que la fiche montre, et ce qu'elle ne montre pas (arbitré le 20/12/2026)

- montré, au-delà de ce que le conseil lisait déjà : les coordonnées d'un locataire sans
  compte (celles du bail), la dernière connexion, la participation (ce qu'elle a voté ou
  publié, jamais le sens d'un vote), l'exclusion de la Communauté, le commentaire du conseil sur un badge ;
- jamais : mot de passe, sessions et jetons, préférences d'affichage, mesure d'audience,
  notifications, appareils appairés. C'est pourquoi `CompteFiche` n'hérite pas de
  `UserRead` : ce qu'elle sert est une liste écrite, pas « tout sauf ».
  🔒 `test_fiches_cs.py` (`CHAMPS_EXCLUS`) refuse leur retour.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel

from app.routers.acces.vues import AccesAdminOut
from app.routers.bailleur.commun import BailArrivantOut
from app.routers.delegations import DelegationRead
from app.routers.lots import LotRead
from app.schemas_nom_servi import NomServi
from app.schemas_ventes import VenteFiche
from app.utils import constats
from app.utils.demandes_acces.schemas import Etape


class PersonneLiee(BaseModel):
    """Quelqu'un que la fiche NOMME — et, s'il a un compte, vers la fiche de qui elle mène."""

    #: `None` : la personne n'a pas de compte (un locataire connu par son bail, un
    #: copropriétaire nommé par le seul fichier des lots) — voir `fiche_sans_compte`.
    id: Optional[int] = None
    nom: str
    #: Le lien au lot (`TypeLien`), le rôle dans un bail ou un mandat — un CODE, que
    #: l'écran rend par sa table (`#lib/liens-lot`).
    lien: Optional[str] = None
    #: Le même, en clair (`utils/libelles_fiche.libelle_lien`).
    lien_libelle: str = ""
    courriel: Optional[str] = None
    telephone: Optional[str] = None
    #: D'où vient ce qu'on en sait quand elle n'a pas de compte : `bail` ou `fichier`.
    source: Optional[str] = None
    #: La référence de SA fiche quand elle n'a pas de compte (`utils/annuaire_sans_compte`) — `None` :
    #: un compte, un bail terminé, ou la fiche même qu'on lit.
    fiche_sans_compte: Optional[str] = None
    #: Sur la fiche d'un lot : les AUTRES lots de cette personne, nommés (« Cave 412 »).
    autres_lots: list[str] = []


class CompteFiche(NomServi):
    """Le compte d'une personne — une liste ÉCRITE de champs (cf. l'en-tête du module)."""

    id: int
    prenom: str
    nom: str
    email: str
    telephone: Optional[str] = None
    photo_url: Optional[str] = None
    societe: Optional[str] = None
    fonction: Optional[str] = None
    statut: str
    statut_libelle: str = ""
    roles: list[str] = []
    roles_libelles: list[str] = []
    actif: bool
    email_verifie: bool = False
    #: `refus` ou `desactivation` quand le compte est fermé, et depuis quand.
    fermeture_compte: Optional[str] = None
    compte_ferme_le: Optional[datetime] = None
    cree_le: datetime
    derniere_connexion: Optional[datetime] = None
    #: Où la personne HABITE (facultatif) — distinct des lots qu'elle possède.
    batiment_nom: Optional[str] = None
    etage_libelle: str = ""
    #: `fr`, `en`, ou `None` = selon son appareil.
    langue: Optional[str] = None
    #: Pour un locataire : le propriétaire qu'il a déclaré à l'inscription.
    nom_proprietaire: Optional[str] = None
    #: `"definitif"`, `"probatoire"` ou `None` (`utils/communaute.ban_en_cours`).
    communaute_exclusion: Optional[str] = None
    communaute_exclu_jusqu_au: Optional[datetime] = None


class LotDeLaPersonne(LotRead):
    """Un lot de la personne — `type_lien` (hérité) dit son lien, ici en clair aussi."""

    type_lien_libelle: str = ""
    #: Qui l'occupe en location : le locataire du bail en cours, puis les comptes liés au lot
    #: comme locataires (un bail ne porte qu'un nom, le conjoint a son lien). Vide sinon.
    occupants: list[PersonneLiee] = []
    #: À qui est ce lot : ses comptes copropriétaires (la personne comprise, avec son
    #: conjoint), sinon le nom du fichier des lots. Vide quand il n'est qu'à elle.
    coproprietaires: list[PersonneLiee] = []


class BailFiche(BailArrivantOut):
    """Un bail, situé : le lot NOMMÉ et ses deux parties, pour une fiche qui en liste
    plusieurs. Le locataire sans compte est celui que le bail décrit (`source="bail"`).
    Lu par le conseil : le bailleur peut manquer (`BailArrivantOut`, #3778)."""

    lot_nom: str = ""
    statut_libelle: str = ""
    bailleur: PersonneLiee
    locataire: PersonneLiee


class MandatFiche(BaseModel):
    """Un mandat de gestion : qui gère quel lot, pour qui, depuis quand."""

    id: int
    lot_id: int
    lot_nom: str = ""
    mandataire: PersonneLiee
    bailleur: PersonneLiee
    type_mandat: str
    date_debut: date
    date_fin: Optional[date] = None
    actif: bool


class DelegationFiche(DelegationRead):
    """Une délégation, son état en clair."""

    statut_libelle: str = ""


class AccesFiche(AccesAdminOut):
    """Un badge ou une télécommande sur la fiche : la vue du conseil, et son type."""

    #: `vigik` ou `telecommande` (`utils/types_acces`) : la fiche mêle les deux.
    type_acces: str
    type_libelle: str = ""
    statut_libelle: str = ""
    #: Ses porteurs qui ont un compte, un par un — `porteur_nom` les colle en un texte, où
    #: un lien ne saurait pas vers qui mener. Vide : `porteur_nom` dit le reste.
    porteurs: list[PersonneLiee] = []


class AffaireFiche(BaseModel):
    """Un dossier (affaire) sur la fiche : de quoi le reconnaître et l'ouvrir."""

    id: int
    numero: str
    titre: str
    statut: str
    etat_libelle: str = ""
    close: bool = False
    lot_id: Optional[int] = None
    lot_nom: Optional[str] = None
    auteur_nom: str = ""
    #: Le même, de quoi mener à sa fiche.
    auteur: PersonneLiee
    cree_le: datetime
    #: Quand le dossier s'est clos — `None` tant qu'il est ouvert.
    ferme_le: Optional[datetime] = None


class DocumentFiche(BaseModel):
    """Un document rattaché au lot."""

    id: int
    titre: str
    publie_le: datetime


class CommandeFiche(BaseModel):
    """Une commande de badge ou de télécommande encore en attente."""

    id: int
    type_libelle: str
    quantite: int
    lot_nom: str = ""
    cree_le: datetime
    #: L'étape à faire (#4370), son rang et leur nombre : « Étape 2 sur 6 ».
    etape: Optional[Etape] = None
    rang: int = 1
    total: int = 1


class ElementParticipation(BaseModel):
    """Un sondage voté, une idée ou une annonce : son titre, sa date, le lien qui l'ouvre."""

    id: int
    titre: str
    #: Le dernier vote pour un sondage ; la publication pour une idée ou une annonce.
    date: datetime
    lien: str


class Participation(BaseModel):
    """Ce que la personne a FAIT dans la Communauté — le détail et ses nombres.

    🔴 Un sondage dit qu'elle a voté, jamais pour quoi : la requête ne lit aucune option
    (`fiches_participation`).
    """

    sondages_votes: int = 0
    idees: int = 0
    annonces: int = 0
    sondages: list[ElementParticipation] = []
    liste_idees: list[ElementParticipation] = []
    liste_annonces: list[ElementParticipation] = []


class FichePersonne(BaseModel):
    """Le dossier d'une personne, dans l'ordre de ses sections."""

    compte: CompteFiche
    lots: list[LotDeLaPersonne] = []
    baux: list[BailFiche] = []
    mandats: list[MandatFiche] = []
    delegations: list[DelegationFiche] = []
    acces: list[AccesFiche] = []
    affaires: list[AffaireFiche] = []
    participation: Participation = Participation()
    commandes: list[CommandeFiche] = []
    #: Une demande de changement de profil attend-elle le conseil ?
    demande_profil_en_attente: bool = False
    a_verifier: list[constats.Constat] = []


class FicheSansCompte(BaseModel):
    """Le dossier d'une personne SANS compte : ce que ses baux et le fichier des lots en
    disent. Les sections qui n'existent que par un compte n'y sont pas."""

    reference: str
    nom_affiche: str
    #: À quels titres on la connaît, en clair (« Copropriétaire », « Locataire »).
    liens_libelles: list[str] = []
    #: Ce qui la nomme : `bail`, `fichier`, ou les deux.
    sources: list[str] = []
    #: TOUTES les coordonnées que portent ses baux en cours — le fichier des lots n'en a pas.
    #: Deux homonymes partagent la fiche : n'en choisir qu'une attribuerait celle de l'autre.
    courriels: list[str] = []
    telephones: list[str] = []
    #: Les comptes qui portent le même nom : la même personne, ou un homonyme. Le nom seul ne
    #: le prouve pas, donc la fiche les montre et n'y renvoie pas d'office.
    comptes_du_meme_nom: list[PersonneLiee] = []
    #: Ce que le regroupement par le nom ne garantit pas, quand il réunit plusieurs lots.
    avertissement: str | None = None
    lots: list[LotDeLaPersonne] = []
    baux: list[BailFiche] = []
    acces: list[AccesFiche] = []
    a_verifier: list[constats.Constat] = []


class FicheLot(BaseModel):
    """Le dossier d'un lot, dans l'ordre de ses sections."""

    lot: LotRead
    personnes: list[PersonneLiee] = []
    baux: list[BailFiche] = []
    mandats: list[MandatFiche] = []
    acces: list[AccesFiche] = []
    affaires: list[AffaireFiche] = []
    documents: list[DocumentFiche] = []
    #: Les ventes enregistrées, la plus récente d'abord (#4129).
    ventes: list[VenteFiche] = []
    a_verifier: list[constats.Constat] = []


class LigneRecherche(BaseModel):
    """Une ligne de la recherche — une personne ou un lot, et ce qui la résume."""

    #: `personne` ou `lot` : vers quelle fiche la ligne mène.
    type: str
    id: int
    titre: str
    sous_titre: str = ""
    #: Les personnes d'un lot (copropriétaire, occupant), les lots d'une personne.
    liens: list[str] = []
    #: Une personne SANS compte (locataire d'un bail, copropriétaire du fichier des lots) :
    #: `fiche_sans_compte` est la référence de sa fiche ; `type` et `id` désignent le premier
    #: de ses lots que les filtres retiennent.
    sans_compte: bool = False
    fiche_sans_compte: str | None = None
    #: Une personne : son compte est ouvert (`comptes.est_compte_ouvert`).
    compte_ouvert: bool = False
    #: Sans compte : chacun de ses lots attend encore le départ du locataire précédent
    #: (`utils/baux_en_cours`) — aucun badge ne se demande pour elle avant son entrée.
    attend_son_entree: bool = False
    nb_a_verifier: int = 0
    #: Un lot : le rang de son copropriétaire, par nom puis prénom (`noms.rangs_de_classement`)
    #: — le premier copropriétaire inscrit, sinon celui du fichier des lots. `None` : aucun
    #: de connu. L'écran qui reclasse les lots par copropriétaire trie sur ce nombre, sans
    #: recomposer la règle (le choix des lots d'un nouvel arrivant, #3883).
    rang_coproprietaire: Optional[int] = None
    #: Ce copropriétaire tel que `liens` l'écrit — l'écran le nomme en tête du lot.
    coproprietaire: str = ""


class Choix(BaseModel):
    """Une valeur proposée par un filtre, avec son libellé dans la langue."""

    valeur: str
    libelle: str


class FiltresRecherche(BaseModel):
    """Les valeurs que les filtres proposent — celles que la copropriété CONTIENT."""

    batiments: list[Choix] = []
    etages: list[Choix] = []
    natures: list[Choix] = []


class ResultatRecherche(BaseModel):
    lignes: list[LigneRecherche] = []
    filtres: FiltresRecherche = FiltresRecherche()

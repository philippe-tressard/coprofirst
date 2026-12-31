"""Ce que lisent et envoient les écrans d'une demande de badge (#4370)."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, NaiveDatetime

from app.models.validations import COMMENTAIRE_DEMANDE_MAX, StatutCommande
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.demandes_acces.reglages import PRIX_MAX_CENTIMES, SEUIL_MAX, SITE_MAX

Raison = Literal["perte", "vol", "supplementaire"]
Etape = Literal["ancien", "stock", "affectation", "site", "remise", "facturation"]
Lieu = Literal["bal_demandeur", "bal_bailleur", "main_propre"]
ModeStock = Literal["par_batiment", "commun"]
#: Pourquoi un code n'entre pas au stock.
MotifEcart = Literal["double", "autre_case", "en_stock", "attribue", "hors_service"]

Montant = Annotated[int, Field(ge=0, le=PRIX_MAX_CENTIMES * 5)]
Commentaire = Annotated[str, Field(max_length=COMMENTAIRE_DEMANDE_MAX)]


# ── Lues ─────────────────────────────────────────────────────────────────────


class DemandeLigne(BaseModel):
    """Une demande dans la liste du conseil."""

    id: int
    #: `vigik` ou `telecommande`.
    type: str
    type_libelle: str
    quantite: int
    raison: Optional[Raison] = None
    #: Le commentaire du demandeur, que lui et le conseil lisent.
    commentaire: Optional[str] = None
    statut: StatutCommande
    cree_le: NaiveDatetime
    traite_le: Optional[NaiveDatetime] = None
    demandeur_nom: str
    #: Connu par son bail ou le fichier des lots : rien ne lui est envoyé.
    sans_compte: bool = False
    lot: str
    batiment_situation: Optional[str] = None
    #: L'étape à faire ; vide quand la demande est close.
    etape: Optional[Etape] = None
    #: « Étape 2 sur 6 » : le rang de l'étape à faire, et leur nombre.
    rang: int
    total: int
    #: L'étape à faire est le stock, et il n'en reste aucun de libre.
    en_attente_de_stock: bool = False


class EtapeFaite(BaseModel):
    cle: Etape
    fait_le: Optional[NaiveDatetime] = None
    fait_par: Optional[str] = None


class BadgeConnu(BaseModel):
    """Un badge que le demandeur a déjà, ou qui est à son lot."""

    id: int
    type: str
    type_libelle: str
    code: str
    statut: str
    statut_libelle: str
    lot: Optional[str] = None


class Remettant(BaseModel):
    id: int
    nom: str


class DemandeDetail(DemandeLigne):
    """Tout ce qu'il faut pour traiter une demande, d'une seule lecture."""

    #: 0 quand le demandeur n'a pas de compte (`sans_compte`) : le contrat promet un nombre.
    user_id: int
    lot_id: int
    #: Lu par le conseil seul.
    commentaire_cs: Optional[str] = None
    #: Le conseil l'a saisie au nom du demandeur : quand, et qui ; vide si c'est le demandeur.
    saisie_le: Optional[NaiveDatetime] = None
    saisie_par: Optional[str] = None
    motif_refus: Optional[str] = None
    traite_par: Optional[str] = None
    etapes: list[EtapeFaite]
    peut_refuser: bool
    #: Sans compte, et sans badge en cours : l'administrateur peut la supprimer (#4404).
    peut_effacer: bool

    #: Ce que la personne a déjà, et le dernier envoi de cette liste.
    badges: list[BadgeConnu]
    liste_envoyee_le: Optional[NaiveDatetime] = None
    liste_verifiee_le: Optional[NaiveDatetime] = None

    #: Les badges que celui-ci peut remplacer, les perdus d'abord ; celui qui a été désactivé.
    remplacables: list[BadgeConnu]
    anciens: list[BadgeConnu] = []

    #: Les codes libres, les plus anciens d'abord, et ceux choisis pour la demande.
    disponibles: list[str]
    #: « Vigik, bât. 2 » : le stock où elle se sert, et si quelqu'un l'a compté.
    stock_libelle: str
    stock_compte: bool
    codes: list[str]

    #: Ce que le badge ouvrira : « Bât. 2 (C) ».
    ouvre: str
    #: Le nom du site de gestion, vide s'il n'est pas réglé, et son adresse s'il en a une.
    site: str
    site_url: Optional[str] = None

    #: Le demandeur loue le lot : le bailleur paie, et sa boîte aux lettres se propose.
    locataire: bool
    #: Le propriétaire à facturer, vide si personne ne le connaît.
    proprietaire_nom: str
    remettants: list[Remettant]
    remis_par_id: Optional[int] = None
    remis_par_nom: Optional[str] = None
    remis_le: Optional[date] = None
    remis_lieu: Optional[Lieu] = None

    #: Le prix réglé fois la quantité ; vide tant qu'aucun prix n'est réglé.
    montant_propose_centimes: Optional[int] = None
    montant_centimes: Optional[int] = None
    #: Qui reçoit la copie de la facturation : le demandeur, et son bailleur.
    recap_a: list[str]
    #: Pourquoi le courriel ne peut pas partir ; vide s'il le peut.
    envoi_impossible: Optional[str] = None


class LigneStockOut(BaseModel):
    type: str
    batiment_id: Optional[int] = None
    libelle: str
    nombre: int
    #: Faux : personne ne l'a compté, le nombre ne dit rien.
    compte: bool
    #: Des Vigik en réserve sans bâtiment : à corriger dans la liste des badges.
    sans_batiment: bool
    en_attente: int
    bas: bool


class StockOut(BaseModel):
    lignes: list[LigneStockOut]
    total_vigik: int
    #: Une ligne au moins n'a jamais été comptée.
    a_initialiser: bool
    dernier_envoi_le: Optional[NaiveDatetime] = None


class CodeEcarteOut(BaseModel):
    code: str
    motif: MotifEcart
    #: La case où il est déjà écrit, la personne qui le détient, ou « perdu ».
    precision: str = ""


class EntreeLueOut(BaseModel):
    type: str
    batiment_id: Optional[int] = None
    nouveaux: list[str]
    ecartes: list[CodeEcarteOut]


class ReglagesAcces(BaseModel):
    """Par type de badge, puis le stock — les réglages du parcours."""

    prix_vigik_centimes: Optional[int] = None
    prix_telecommande_centimes: Optional[int] = None
    site_vigik: str = ""
    site_telecommande: str = ""
    stock_vigik: ModeStock
    seuil: int


class PrixType(BaseModel):
    type: str
    prix_centimes: Optional[int] = None


class ConditionsCommande(BaseModel):
    """Ce qu'une demande coûtera, et à qui — dit avant de l'envoyer."""

    prix: list[PrixType]
    #: Le demandeur loue ce lot : le syndic facturera son bailleur.
    facture_au_bailleur: bool


class LotDemandeur(BaseModel):
    id: int
    nom_du_lot: str
    batiment_situation: Optional[str] = None
    #: Il loue ce lot : le syndic facturera son bailleur.
    facture_au_bailleur: bool


class DemandeurOut(BaseModel):
    """Pour qui le conseil saisit une demande : ses lots, et ce qu'un badge coûtera."""

    prix: list[PrixType]
    lots: list[LotDemandeur]


# ── Reçues ───────────────────────────────────────────────────────────────────


class AncienIn(CorpsRecu):
    #: Un par badge demandé au plus ; vide : ils ne sont pas dans la liste.
    objet_ids: list[int] = Field(default=[], max_length=5)
    #: Désactivé sur le lecteur ou dans le site de gestion : l'étape l'exige.
    desactive: Literal[True]


class CodesIn(CorpsRecu):
    codes: list[TexteCourt] = Field(min_length=1, max_length=5)


class RemiseIn(CorpsRecu):
    remis_par_id: Optional[int] = None
    remis_par_nom: Optional[Annotated[str, Field(max_length=120)]] = None
    le: date
    lieu: Lieu


class FacturationIn(CorpsRecu):
    montant_centimes: Optional[Montant] = None
    #: La facturation est faite autrement : aucun courriel ne part.
    sans_envoi: bool = False


class RefusIn(CorpsRecu):
    motif: Optional[Commentaire] = None


class CommentaireIn(CorpsRecu):
    commentaire: Optional[Commentaire] = None


class EntreeIn(CorpsRecu):
    type: Literal["vigik", "telecommande"]
    batiment_id: Optional[int] = None
    #: Un code par ligne.
    codes: str = ""


class AjoutStockIn(CorpsRecu):
    entrees: list[EntreeIn] = Field(min_length=1, max_length=50)
    #: Dire ce qui serait ajouté et laissé de côté, sans rien enregistrer.
    verifier: bool = False


class ReglagesAccesIn(CorpsRecu):
    prix_vigik_centimes: Optional[Annotated[int, Field(ge=0, le=PRIX_MAX_CENTIMES)]] = None
    prix_telecommande_centimes: Optional[Annotated[int, Field(ge=0, le=PRIX_MAX_CENTIMES)]] = None
    site_vigik: Annotated[str, Field(max_length=SITE_MAX)] = ""
    site_telecommande: Annotated[str, Field(max_length=SITE_MAX)] = ""
    stock_vigik: ModeStock
    seuil: int = Field(ge=0, le=SEUIL_MAX)

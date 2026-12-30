"""Modèles SQLModel.

`Perimetre`, et depuis le 13/08/2026 `Copropriete`/`Batiment`/`Lot`,
vivent dans leur propre module, comme tout modèle qui a un domaine :
`core.py` a dépassé 1 500 lignes, et n'est repassé sous 500 que le 28/09/2026
(#779). Il ne reçoit plus de classe (`test_core_sans_modele_neuf.py`).

L'import ci-dessous n'est pas décoratif : c'est lui qui enregistre la table
auprès de SQLModel avant `create_all`. Un modèle défini dans un module que
personne n'a importé n'existe pas pour `metadata.create_all`, et la table
manquerait sans le moindre message.
"""

from app.models.copropriete import (  # patrimoine PHYSIQUE, extrait le 13/08/2026
    Batiment as Batiment,
    Copropriete as Copropriete,
    Lot as Lot,
)
from app.models.courriel import CourrielReleve as CourrielReleve
from app.models.courriel import RelanceCourriel as RelanceCourriel
from app.models.courriel import ReponseRelance as ReponseRelance
from app.models.courriel import FilCourriel as FilCourriel
from app.models.courriel import MessageVerse as MessageVerse
from app.models.courriel import VersementCourriel as VersementCourriel
from app.models.courriel import CourrielAClasser as CourrielAClasser
from app.models.perimetre import LotPerimetre as LotPerimetre
from app.models.plan import PlanBatiment as PlanBatiment
from app.models.plan import PlanNiveau as PlanNiveau
from app.models.plan import PlanPhoto as PlanPhoto
from app.models.plan import PlanRepere as PlanRepere
from app.models.plan import PlanZone as PlanZone
from app.models.plan import PlanZoneLot as PlanZoneLot
from app.models.perimetre import Perimetre as Perimetre
from app.models.equipements import Equipement as Equipement
from app.models.equipements import EquipementPerimetre as EquipementPerimetre
from app.models.materiel import DetentionObjet as DetentionObjet
from app.models.materiel import ObjetCommun as ObjetCommun
from app.models.charges import CleDeCharges as CleDeCharges
from app.models.charges import QuotePartLot as QuotePartLot
from app.models.etat_descriptif import ImportEtatDescriptif as ImportEtatDescriptif
from app.models.etat_descriptif import LigneEtatDescriptif as LigneEtatDescriptif
from app.models.whatsapp import WhatsAppLog as WhatsAppLog
from app.models.whatsapp import WhatsAppScheduled as WhatsAppScheduled
from app.models.gouvernance import AgCsInfo as AgCsInfo
from app.models.gouvernance import MembreCS as MembreCS
from app.models.gouvernance import MembreSyndic as MembreSyndic
from app.models.gouvernance import SyndicInfo as SyndicInfo
from app.models.evenement import EvenementEvolution as EvenementEvolution
from app.models.affaires_liees import AffaireLiee as AffaireLiee
from app.models.fichiers_recus import FichierEfface as FichierEfface
from app.models.fichiers_recus import FichierRecu as FichierRecu
from app.models.ia import AppelIA as AppelIA
from app.models.diagnostics import DiagnosticRapport as DiagnosticRapport
from app.models.diagnostics import DiagnosticType as DiagnosticType
from app.models.lot_import import LotImport as LotImport
from app.models.acces import PersonneExterieure as PersonneExterieure
from app.models.acces import RemiseAcces as RemiseAcces
from app.models.demandes_acces import EtapeDemandeAcces as EtapeDemandeAcces
from app.models.demandes_acces import StockAcces as StockAcces
from app.models.bailleur import GesteBail as GesteBail
from app.models.bailleur import LocationBail as LocationBail
from app.models.delegations import Delegation as Delegation
from app.models.synthese import SyntheseAffaire as SyntheseAffaire
from app.models.synthese import TentativeSynthese as TentativeSynthese
from app.models.reglement import QuestionReglement as QuestionReglement
from app.models.reglement import TexteReglement as TexteReglement
from app.models.points_conseil import CommentairePoint as CommentairePoint
from app.models.points_conseil import CompteRenduAffaire as CompteRenduAffaire
from app.models.points_conseil import PointConseil as PointConseil
from app.models.points_conseil import PresentPoint as PresentPoint
from app.models.conservation import ArchiveAffaires as ArchiveAffaires
from app.models.avis import Avis as Avis
from app.models.residence import FaqItem as FaqItem
from app.models.residence import RegleResidence as RegleResidence
from app.models.notifications import Notification as Notification
from app.models.appareils import Appareil as Appareil
from app.models.reglages import ConfigSite as ConfigSite
from app.models.ecrans import AppairageEcran as AppairageEcran
from app.models.ecrans import Television as Television
from app.models.remontees import RemonteeBug as RemonteeBug
from app.models.remontees import RemonteeMessage as RemonteeMessage
from app.models.masquages import MasquageAuteur as MasquageAuteur
from app.models.identites import IdentiteExterne as IdentiteExterne
from app.models.identites import TentativeExterne as TentativeExterne
from app.models.connexion_app import CodeConnexionApp as CodeConnexionApp
from app.models.passkeys import DefiPasskey as DefiPasskey
from app.models.passkeys import Passkey as Passkey
from app.models.arrivees import ArriveeBien as ArriveeBien
from app.models.arrivees import ArriveeDeclaree as ArriveeDeclaree
from app.models.departs import DepartCompte as DepartCompte
from app.models.ventes import Vente as Vente
from app.models.ventes import VenteEffet as VenteEffet
from app.models.ventes import VenteLot as VenteLot
from app.models.ventes import VentePartie as VentePartie

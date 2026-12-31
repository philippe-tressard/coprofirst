"""Les demandes qu'une administration doit **trancher** — accès, profil.

Extraites de `core.py` le 17/08/2026, au fil de l'eau : le fichier faisait 1 269
lignes et le garde-fou de modularité (rang 1, `standards/02` §6) a refusé qu'il
grossisse pour recevoir `Utilisateur.decision_compte_le` (#399). La règle est
« on découpe le fichier QUAND on y touche ».

Le périmètre retenu est la **rubrique**, pas un intervalle de lignes : ces deux
files vivaient à 900 lignes l'une de l'autre dans `core.py` alors qu'elles sont
la même notion — une demande déposée par un résident, qui attend une décision, et
qui alimente les mêmes écrans (l'onglet « Comptes & accès » de l'Espace CS, la
file de `/admin`) et le même compteur de tableau de bord.

La **troisième** file, les comptes en attente de validation, n'a pas de table à
elle : c'est un état de `Utilisateur`, qui reste dans `core.py` avec le reste du
modèle. La question « ce compte attend-il une décision ? » vit, elle, dans
`app/utils/comptes.py` — un seul endroit, parce qu'elle était écrite trois fois.

Même geste que `copropriete.py` (13/08), `annonce_hall.py` (15/08) et
`communaute.py` (16/08), et même précaution : les noms restent **ré-exportés par
`core.py`**, si bien qu'aucun module appelant n'a une ligne à changer. C'est
aussi ce qui garantit que les tables restent enregistrées dans les métadonnées
SQLModel — un modèle défini dans un module que personne n'importe n'existe pas
pour `create_all`, ni pour Alembic.
"""

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import CheckConstraint, Field, SQLModel, col

from app.utils import horloge

# ──────────────────────────────────────────────
#  Accès (Vigik / Télécommandes)
# ──────────────────────────────────────────────


class StatutCommande(str, Enum):
    en_attente = "en_attente"
    acceptee = "acceptee"
    refusee = "refusee"


#: La longueur d'un commentaire sur une demande — quelques phrases, pas un dossier.
COMMENTAIRE_DEMANDE_MAX = 1000


class CommandeAcces(SQLModel, table=True):
    """Une demande de badge ou de télécommande, de son dépôt à la facturation.

    `statut` reste `en_attente` tant que le conseil la traite (#4370) : les étapes faites se
    lisent dans `etape_demande_acces`, et les règles dans `utils/demandes_acces`. Les colonnes
    qui suivent `traite_le` sont ce que ces étapes ont décidé ; vides, la demande n'en est pas
    là — ou elle a été réglée d'un geste (✓/✗), comme le font encore les apps publiées.
    """

    __tablename__ = "commande_acces"
    __table_args__ = (
        CheckConstraint(
            "(user_id IS NULL) <> (demandeur_nom IS NULL)", name="ck_commande_acces_demandeur"
        ),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    #: Le demandeur. Vide : il n'a pas de compte, `demandeur_nom` le nomme
    #: (`demandes_acces.demandeurs`) ; rien ne lui est envoyé.
    user_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    #: 🔒 Le nom d'un demandeur SANS compte, tel que son bail ou le fichier des lots l'écrit.
    #: La demande entière s'efface un an après sa fin (`demandes_acces/conservation`).
    demandeur_nom: Optional[str] = None
    lot_id: int = Field(foreign_key="lot.id")
    type: str  # vigik | telecommande
    quantite: int = 1
    #: Ce que le demandeur écrit : lu par lui et par le conseil, jamais envoyé au syndic ni au
    #: bailleur. Le nom vient d'avant #4370, où la raison s'écrivait en toutes lettres.
    motif: Optional[str] = None
    statut: StatutCommande = StatutCommande.en_attente
    traite_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    motif_refus: Optional[str] = None
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    traite_le: Optional[NaiveDatetime] = None
    #: Le dernier geste fait sur elle : une étape, un commentaire du conseil. Une demande qui ne
    #: finit jamais compte de là (`demandes_acces/conservation`).
    mouvement_le: Optional[NaiveDatetime] = None
    #: Pourquoi : « perte », « vol » ou « supplementaire » (`demandes_acces.etapes`). `None` :
    #: une demande d'avant #4370, ou d'une app qui n'envoie que le texte.
    raison: Optional[str] = Field(default=None, max_length=20)
    #: 🔒 Le mot du conseil sur la demande : lu par le conseil SEUL.
    commentaire_cs: Optional[str] = None
    #: Les badges perdus ou volés que ceux-ci remplacent, leurs identifiants en JSON.
    anciens_objets: Optional[str] = None
    #: Les codes choisis, en JSON : autant que la quantité demandée.
    codes_pris: Optional[str] = None
    #: Qui l'a remis : un membre du conseil, ou un nom écrit (« une autre personne »).
    remis_par_id: Optional[int] = Field(
        default=None, foreign_key="utilisateur.id", index=True, ondelete="SET NULL"
    )
    remis_par_nom: Optional[str] = Field(default=None, max_length=120)
    remis_le: Optional[date] = None
    #: Où : `demandes_acces.etapes.LIEUX`.
    remis_lieu: Optional[str] = Field(default=None, max_length=20)
    #: Le bail du demandeur quand le badge lui a été affecté : c'est ce bailleur qui paie, même si
    #: le locataire est parti depuis. Un repère, sans clé, comme `RemiseAcces.bail_id`. Celui d'un
    #: locataire sans compte se note dès la saisie : c'est ce bail qui le désigne.
    bail_id: Optional[int] = None
    #: Ce que le syndic a été prié de facturer, pour toute la demande.
    montant_centimes: Optional[int] = None

    @property
    def sans_compte(self) -> bool:
        """Le demandeur n'a pas de compte : `demandeur_nom` le nomme, et rien ne lui est envoyé."""
        return self.user_id is None


def clause_sans_compte():
    """La même question, dans une requête. Son contraire : `~clause_sans_compte()`."""
    return col(CommandeAcces.user_id).is_(None)


# ──────────────────────────────────────────────
#  Demandes de modification de profil
# ──────────────────────────────────────────────


class StatutDemandeProfil(str, Enum):
    en_attente = "en_attente"
    approuvee = "approuvee"
    rejetee = "rejetee"


class DemandeModificationProfil(SQLModel, table=True):
    """Demande de modification du type de résident ou du bâtiment, soumise à validation CS."""

    __tablename__ = "demande_modification_profil"

    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", index=True)
    statut_souhaite: Optional[str] = None  # valeur de StatutUtilisateur souhaitée
    batiment_id_souhaite: Optional[int] = Field(default=None, foreign_key="batiment.id")
    motif: Optional[str] = None  # justification libre de l'utilisateur
    statut_demande: StatutDemandeProfil = StatutDemandeProfil.en_attente
    motif_refus: Optional[str] = None
    traite_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    traite_le: Optional[NaiveDatetime] = None


# ──────────────────────────────────────────────
#  Demandes de suppression de compte (#2699)
# ──────────────────────────────────────────────


class StatutDemandeSuppression(str, Enum):
    ouverte = "ouverte"
    traitee = "traitee"
    retiree = "retiree"


class DemandeSuppressionCompte(SQLModel, table=True):
    """Une personne demande l'effacement de SON compte ; l'administration le traite (#2699).

    Même famille que les deux files ci-dessus : une demande déposée par un
    résident, qui attend un geste de l'administration. La référence au compte
    est OBLIGATOIRE : la ligne part avec le compte qu'elle demande d'effacer
    (`suppression_compte.CONTENUS_PERSONNELS`) — le journal de sécurité garde,
    lui, la seule trace du traitement. Règles : `utils/demande_suppression`.
    """

    __tablename__ = "demande_suppression_compte"

    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", index=True)
    motif: Optional[str] = None  # facultatif, libre ; effacé avec la ligne
    #  Une chaîne, pas un type énuméré de PostgreSQL : un statut de plus ne
    #  demande alors aucune migration de type (même choix que `courriel_a_classer`).
    statut: str = Field(default=StatutDemandeSuppression.ouverte.value, index=True)
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    traitee_le: Optional[NaiveDatetime] = None
    traitee_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    retiree_le: Optional[NaiveDatetime] = None

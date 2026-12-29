"""La location d'un lot — le bail, et les objets remis au locataire.

Extrait de `core.py` le 28/09/2026, au fil de l'eau (#779, modularité). Le
domaine est celui du paquet `routers/bailleur/` (baux, objets, accès), d'où le
nom du module.

Aucune `Relationship` ne sort d'ici : les deux tables ne se lient qu'entre elles,
et `Utilisateur`/`Lot` ne sont visés que par clé étrangère.

Ré-exportées par `core.py` : les imports existants ne bougent pas, et c'est cet
import qui enregistre les tables auprès de SQLModel.
"""

from datetime import date
from enum import Enum
from typing import List, Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, Relationship, SQLModel

from app.utils import horloge


class StatutBail(str, Enum):
    actif = "actif"  # locataire en place
    termine = "termine"  # locataire parti
    en_cours_sortie = "en_cours_sortie"  # préavis en cours


class StatutObjet(str, Enum):
    en_possession = "en_possession"  # remis, pas encore rendu
    rendu = "rendu"  # rendu à la sortie
    perdu = "perdu"  # déclaré perdu
    non_remis = "non_remis"  # prévu mais pas encore remis


class TypeObjet(str, Enum):
    cle = "cle"
    telecommande = "telecommande"
    vigik = "vigik"
    autre = "autre"


class LocationBail(SQLModel, table=True):
    """Contrat locatif : lie un bailleur, un locataire (compte ou coordonnées libres) et un lot."""

    __tablename__ = "location_bail"

    id: Optional[int] = Field(default=None, primary_key=True)
    lot_id: int = Field(foreign_key="lot.id", index=True)
    #  Vide : le lot n'a pas de copropriétaire inscrit — le locataire arrivant que
    #  saisit le CS (#3778). Le copropriétaire le reprend en se rattachant au lot
    #  (`utils/bailleur_du_lot`). ⚠️ Les routes que lisent les apps publiées ne
    #  servent jamais un bail sans bailleur : leur contrat dit `integer`.
    bailleur_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)

    # Locataire — soit un compte enregistré, soit des coordonnées libres
    locataire_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    locataire_nom: Optional[str] = None
    locataire_prenom: Optional[str] = None
    locataire_email: Optional[str] = None
    locataire_telephone: Optional[str] = None

    #  Vide : personne ne la connaît (#3956). Servie par `utils/entree_bail`.
    date_entree: Optional[date] = None
    date_sortie_prevue: Optional[date] = None
    date_sortie_reelle: Optional[date] = None
    statut: StatutBail = StatutBail.actif
    notes: Optional[str] = None
    #  Le conseil a publié le message de bienvenue de ce locataire (#3935) : une fois par
    #  PERSONNE, donc posé sur tous ses baux en cours (`utils/bienvenue_locataire`).
    bienvenue_le: Optional[NaiveDatetime] = None

    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    mis_a_jour_le: NaiveDatetime = Field(default_factory=horloge.maintenant)

    objets: List["RemiseObjet"] = Relationship(back_populates="bail")


class RemiseObjet(SQLModel, table=True):
    """Objet physique remis (ou à remettre) au locataire dans le cadre d'un bail."""

    __tablename__ = "remise_objet"

    id: Optional[int] = Field(default=None, primary_key=True)
    bail_id: int = Field(foreign_key="location_bail.id", index=True)
    type: TypeObjet = TypeObjet.autre
    libelle: str  # ex. "Clé Porte palière", "Télécommande Parking"
    quantite: int = 1
    reference: Optional[str] = None  # ex. "TC-042", "VGK-007"
    statut: StatutObjet = StatutObjet.en_possession
    remis_le: Optional[date] = None
    rendu_le: Optional[date] = None
    notes: Optional[str] = None
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)

    bail: Optional[LocationBail] = Relationship(back_populates="objets")


class NatureGeste(str, Enum):
    """Ce qui a été fait sur un bail (`GesteBail.geste`)."""

    cree = "cree"
    corrige = "corrige"
    termine = "termine"
    supprime = "supprime"
    locataire_inscrit = "locataire_inscrit"  # son compte est rattaché au bail
    bailleur_inscrit = "bailleur_inscrit"  # le copropriétaire inscrit reprend le bail
    bailleur_retire = "bailleur_retire"  # son lien au lot est retiré : le bail reste au lot
    objet_remis = "objet_remis"
    objet_corrige = "objet_corrige"
    objet_rendu = "objet_rendu"
    objet_perdu = "objet_perdu"
    objet_supprime = "objet_supprime"
    rendu_par_locataire = "rendu_par_locataire"  # il rend le lot à son bailleur (#4055)
    retire = "retire"  # le bailleur retire le lot à un locataire rattaché sans bail
    commente = "commente"
    vendu = "vendu"  # le lot est vendu : le bail continue avec le nouveau copropriétaire (#4129)
    vente_annulee = "vente_annulee"
    meme_foyer = "meme_foyer"  # le conseil dit que deux locataires vivent ensemble (#4323)
    #: Le bail écrit au départ d'un locataire qui n'en avait pas (`utils/second_locataire/gestes`,
    #: seul à l'écrire) : il s'efface avec son historique (`utils/purge_historique_bail`).
    parti_sans_bail = "parti_sans_bail"


class MotifRetour(str, Enum):
    """Pourquoi le locataire rend un lot (#4055)."""

    jamais_remis = "jamais_remis"
    rendu = "rendu"


class GesteBail(SQLModel, table=True):
    """Un geste fait sur un bail, son inventaire ou un lot loué sans bail — QUI, QUOI, QUAND (#3974).

    L'historique lu en cas de litige. Il survit au bail : `bail_id` et `lot_id` sont des
    repères, sans clé. `bailleur_id` et `locataire_id` disent à qui le bail était AU
    MOMENT du geste : c'est ce qui permet de le lire quand le bail n'existe plus.
    Les badges ont leur propre table (`RemiseAcces`) ; les deux se lisent ensemble.

    ⚠️ Aucun nom, courriel, téléphone ni texte de note : `changements` nomme le champ
    touché, et n'en garde la valeur que pour une date, un libellé d'objet, sa quantité.
    Seule exception, décidée par Philippe le 25/12/2026 (#4055) : `commentaire`, que son
    auteur écrit POUR être lu des deux parties. Il ne se modifie ni ne se retire.
    Ne s'écrit que par `utils/historique_bail.tracer` ; s'efface par
    `utils/purge_historique_bail`.
    """

    __tablename__ = "geste_bail"

    id: Optional[int] = Field(default=None, primary_key=True)
    #: Vide : le lot était loué sans bail (`utils/retour_lot`, #4055).
    bail_id: Optional[int] = Field(default=None, index=True)
    lot_id: int = Field(index=True)
    geste: str = Field(max_length=20)
    #: Le libellé de l'objet remis, tel qu'il était au geste ; vide pour le bail lui-même.
    objet: Optional[str] = None
    #: JSON : `[{"champ", "avant", "apres"}]`.
    changements: Optional[str] = None
    #: La valeur de `MotifRetour`, quand le locataire rend le lot.
    motif: Optional[str] = Field(default=None, max_length=20)
    commentaire: Optional[str] = Field(default=None, max_length=500)
    acteur_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    bailleur_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    locataire_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    le: NaiveDatetime = Field(default_factory=horloge.maintenant)

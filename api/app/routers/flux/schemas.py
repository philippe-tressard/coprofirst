"""Flux — contrat de sortie de l'endpoint.

Extrait de `flux.py` le 08/08/2026, sans modification. Voir `__init__.py` pour
la règle de découpage.

Ces trois modèles sont le **contrat avec le front** : `FluxCard` et
`FluxVignette` lisent `meta` par clé. Ajouter une rubrique n'autorise pas à
inventer une clé de plus pour une notion qui en a déjà une — une photo se
transmet sous `photos_urls`, partout, sinon la rubrique est la seule à ne pas
avoir d'aperçu.
"""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel

from app.utils.badges_fil import EtiquetteFil
from app.utils.registre_fil import Registre


class FluxItem(BaseModel):
    id: str = ""  # e.g. "ev_42", "tk_15", "pub_7", "dv_3", "sond_1"
    type: str  # ticket_resolu, ticket_ouvert, publication, evenement, sondage_clos, sondage_ouvert
    date: datetime
    cree_le: Optional[datetime] = None
    titre: str
    detail: Optional[str] = None
    badges: list[str] = []
    #: Les badges servis (#3325) : texte dans la langue du lecteur et teinte, posés au
    #: point d'assemblage par `utils/badges_fil.servir`. Le site les lit ; `badges` en
    #: garde les textes, dans la même langue, pour les apps.
    etiquettes: list[EtiquetteFil] = []
    icon: str = ""
    lien: Optional[str] = None
    meta: dict = {}
    #: « Cet élément me concerne-t-il ? » (#2215) — posé au point d'assemblage du fil
    #: par la règle de l'accès ; `None` pour ce qui ne porte aucun lieu.
    me_concerne: Optional[bool] = None
    #: Le fil d'une PÉRIODE seulement (`GET /flux?du=&au=`, #2834) : le jour où la carte
    #: se range, et pourquoi — son échéance, ou sa publication. `None` hors période.
    jour: Optional[date] = None
    rattachement: Optional[Literal["echeance", "publication"]] = None
    #: Le registre de la carte — `urgent`, `epingle` ou `fil` (#3169), posé au point
    #: d'assemblage par la règle unique (`utils/registre_fil`). Le site la lit ; les apps
    #: iOS et Android la recomposent encore, leurs tickets portent la lecture du champ.
    registre: Registre = "fil"


class RendezVous(BaseModel):
    """Le prochain rendez-vous de l'agenda : une affaire DATÉE, visible de qui lit.

    La pastille « Calendrier » de l'accueil le montre — date et titre — et mène à
    l'affaire (#2397). Une affaire porte sa date dans `debut` (section « Quand »,
    #1092) ; c'est ce qui la range sous le filtre Calendrier (`nature_affaire.natures`).
    """

    id: int
    titre: str
    debut: datetime
    fin: Optional[datetime] = None


class FluxSante(BaseModel):
    tickets_ouverts: int = 0
    tickets_urgents: int = 0
    resolution_moyenne_heures: Optional[float] = None
    sondages_actifs: int = 0
    #  Deux compteurs et non un, parce qu'il y a deux écrans : `validations_cs`
    #  annonce l'onglet « Comptes & accès » de l'Espace CS (comptes + demandes
    #  d'accès), `validations_admin` la file de `/admin` — les deux mêmes, plus
    #  les demandes de modification de profil, qui ne se traitent que là. Chacun
    #  vaut 0 pour qui ne voit pas la pastille correspondante (#399).
    validations_cs: int = 0
    validations_admin: int = 0
    tickets_relance_syndic: int = 0
    prochains: list[dict] = []
    #: Le prochain rendez-vous, ou `None` s'il n'y en a pas (#2397).
    rendez_vous: Optional[RendezVous] = None


class FluxResponse(BaseModel):
    items: list[FluxItem] = []
    sante: FluxSante = FluxSante()
    #: 🔴 Le délai d'archivage du site, en jours (#2060) : ce qui sépare « récent »
    #: d'« plus ancien » à l'accueil. L'écran le lisait dans la configuration
    #: publique, où la clé n'est pas — il restait à 30 jours quel que soit le
    #: réglage. Envoyé avec le fil, aux seuls connectés.
    delai_recent_jours: int


class EpinglesCompte(BaseModel):
    total: int = 0
    publications: int = 0
    evenements: int = 0
    #: Les affaires épinglées non closes, au bandeau depuis #3653.
    affaires: int = 0

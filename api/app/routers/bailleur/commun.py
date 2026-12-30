"""Ce que les quatre modules du bailleur partagent : l'accès à un bail, et les
schémas d'entrée/sortie.

🔴 `_get_bail_or_404` est la RÈGLE D'AUTORISATION de ce domaine — « ce bail est
le vôtre, ou vous êtes admin/CS ». Elle vit ici et **nulle part ailleurs** : une
règle d'autorisation écrite deux fois se durcit une fois sur deux, et ce dépôt a
déjà payé ce prix avec `_require_bailleur` (17 endpoints sur un doublon posé hors
du module central).
"""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.auth.appartenance import conseil_decide_des_acces
from app.utils.bailleur_du_lot import coproprietaires_des_lots
from app.utils.bienvenue_locataire import arrivees_anciennes, bienvenues_publiees
from app.utils.entree_bail import entree_servie
from app.utils.ordre_baux import ranger_par_personne
from app.utils.lecture import lire_objet
from app.utils.locataire_du_bail import champs_du_locataire
from app.utils.proprietaires_du_lot import noms_des_bailleurs
from app.models.core import (
    StatutBail,
    StatutObjet,
    TypeObjet,
)
from app.schemas_communs import CorpsRecu, TexteCourt


# ── Helpers ──────────────────────────────────────────────────────────────────

#  🔴 La règle « ce bail est le vôtre » vit dans `auth/appartenance` depuis
#  #1028 : une règle d'autorisation ne s'écrit pas chez un routeur, et celle-ci
#  était invisible à `test_autorisation` (ce n'est pas un `Depends`).
#  Pas d'alias local qui déléguerait — il ferait croire à deux notions
#  (`standards/02` §1.6) : les appelants importent directement la fonction.


# ── Schemas in / out ─────────────────────────────────────────────────────────


class ObjetRecuOut(BaseModel):
    """Un objet de l'inventaire tel que le LOCATAIRE le lit : sans la note du bailleur (#3974)."""

    id: int
    bail_id: int
    type: TypeObjet
    libelle: str
    quantite: int
    reference: Optional[str]
    statut: StatutObjet
    remis_le: Optional[date]
    rendu_le: Optional[date]
    cree_le: datetime

    model_config = ConfigDict(from_attributes=True)


class ObjetOut(ObjetRecuOut):
    """Le même, pour le bailleur et le conseil."""

    notes: Optional[str]


class BailOut(BaseModel):
    id: int
    lot_id: int
    bailleur_id: int
    locataire_id: Optional[int]
    locataire_nom: Optional[str]
    locataire_prenom: Optional[str]
    locataire_email: Optional[str]
    locataire_telephone: Optional[str]
    date_entree: date
    #: Faux : personne ne connaît la date ; `date_entree` est le jour de la saisie (#3956).
    date_entree_connue: bool = True
    date_sortie_prevue: Optional[date]
    date_sortie_reelle: Optional[date]
    statut: StatutBail
    notes: Optional[str]
    cree_le: datetime
    mis_a_jour_le: datetime
    objets: List[ObjetOut] = []

    #  « Prénom NOM » du locataire (#2633) : celui de son COMPTE s'il en a un — son
    #  inscription fait foi —, sinon celui saisi au bail ; `''` s'il manque (#3778).
    #  Posé par `lire_baux`, qui lit les comptes d'une requête.
    locataire_nom_affiche: str
    #  La PERSONNE du locataire : les baux de même clé forment un bloc à l'écran
    #  (`utils/locataire_du_bail.champs_du_locataire`). Posée par `lire_baux`.
    locataire_cle: str

    class Config:
        from_attributes = True


class BailArrivantOut(BailOut):
    """Un bail tel que le CONSEIL le lit : son bailleur peut manquer (#3778).

    Le locataire arrivant que le conseil saisit sur le lot d'un copropriétaire sans
    compte n'a pas de bailleur. ⚠️ `BailOut` le dit `int`, et les apps publiées le
    décodent ainsi : un vide les casserait. Ces baux ne passent donc QUE par les
    routes du conseil (`routers/bailleur/arrivants`), sous ce schéma-ci.
    """

    bailleur_id: Optional[int] = None
    #: « Prénom NOM » du bailleur, inscrit ou non ; vide si personne ne le connaît
    #: (`utils/proprietaires_du_lot.noms_des_bailleurs`). Au conseil seul. `None` : non calculé —
    #: la fiche d'une personne (`BailFiche`) nomme le sien par `bailleur`.
    bailleur_nom_affiche: Optional[str] = None
    #: Le conseil confie et reprend les badges de ce bail : le lot n'a aucun
    #: copropriétaire inscrit (`appartenance.conseil_decide_des_acces`, #3934).
    acces_par_le_conseil: bool = False
    #: Le locataire a déjà son message de bienvenue, du conseil ou le sien : le geste ne
    #: s'offre plus (`utils/bienvenue_locataire`, #3935).
    bienvenue_publiee: bool = False
    #: Entré depuis deux mois ou plus : ce n'est plus un arrivant, le message de bienvenue
    #: ne s'offre plus (`utils/bienvenue_locataire.arrivees_anciennes`).
    arrivee_ancienne: bool = False


def lire_baux(session, baux, schema: type[BailOut] = BailOut) -> list[BailOut]:
    """Les baux servis, le locataire de chacun lu d'UNE requête (`utils/locataire_du_bail`),
    rangés par personne, son logement en premier (`utils/ordre_baux`)."""
    baux = list(baux)
    champs = champs_du_locataire(session, baux)
    if issubclass(schema, BailArrivantOut):
        inscrits = coproprietaires_des_lots(session, {b.lot_id for b in baux})
        for b in baux:
            champs[b.id]["acces_par_le_conseil"] = conseil_decide_des_acces(b, inscrits[b.lot_id])
        cles = {id_: c["locataire_cle"] for id_, c in champs.items()}
        for id_, publiee in bienvenues_publiees(session, baux, cles).items():
            champs[id_]["bienvenue_publiee"] = publiee
        for id_, ancienne in arrivees_anciennes(session, cles).items():
            champs[id_]["arrivee_ancienne"] = ancienne
        for id_, nom in noms_des_bailleurs(session, baux).items():
            champs[id_]["bailleur_nom_affiche"] = nom
    ranges = ranger_par_personne(session, baux, {i: c["locataire_cle"] for i, c in champs.items()})
    return [lire_objet(schema, b, **champs[b.id], **entree_servie(b)) for b in ranges]


#  🔴 `BailCreate` A ÉTÉ RETIRÉ le 12/09/2026 (#932), avec l'endpoint qu'il
#  servait : il ne différait de `BailCreateMulti` que par `lot_id: int` au lieu
#  de `lot_ids: List[int]`. Neuf champs recopiés pour une différence de pluriel —
#  et le schéma est ce qui fige un contrat : deux copies divergent au premier
#  champ ajouté d'un seul côté.


class BailCreateMulti(CorpsRecu):
    """Création d'un bail sur plusieurs lots simultanément (un LocationBail par lot)."""

    lot_ids: List[int]
    locataire_id: Optional[int] = None
    locataire_nom: Optional[TexteCourt] = None
    locataire_prenom: Optional[TexteCourt] = None
    locataire_email: Optional[TexteCourt] = None
    locataire_telephone: Optional[TexteCourt] = None
    date_entree: Optional[date] = None
    date_sortie_prevue: Optional[date] = None
    notes: Optional[str] = None


class BailUpdate(CorpsRecu):
    locataire_id: Optional[int] = None
    locataire_nom: Optional[TexteCourt] = None
    locataire_prenom: Optional[TexteCourt] = None
    locataire_email: Optional[TexteCourt] = None
    locataire_telephone: Optional[TexteCourt] = None
    #  Se complète ou se corrige après coup (#3956) ; absent du corps, il ne bouge pas.
    date_entree: Optional[date] = None
    date_sortie_prevue: Optional[date] = None
    notes: Optional[str] = None


class BailTerminer(CorpsRecu):
    date_sortie_reelle: Optional[date] = None


class ObjetCreate(CorpsRecu):
    type: TypeObjet = TypeObjet.autre
    libelle: TexteCourt
    quantite: int = 1
    reference: Optional[TexteCourt] = None
    remis_le: Optional[date] = None
    notes: Optional[str] = None


class ObjetUpdate(CorpsRecu):
    #  🔴 `type` et `remis_le` AJOUTÉS le 06/09/2026 (#806). Sans eux, corriger
    #  une saisie n'était possible qu'à moitié : un objet enregistré « Clé » alors
    #  que c'était un Vigik, ou remis à la mauvaise date, imposait de le supprimer
    #  et de le ressaisir — donc de perdre sa ligne d'inventaire.
    #
    #  ⚠️ C'est ce qui permet au formulaire de correction d'être EXACTEMENT celui
    #  de la création. Un schéma plus pauvre que son jumeau force l'écran à
    #  diverger, et la divergence se déclare ensuite comme une dette (`api`, R4 du
    #  cadre d'interface) — autant ne pas la créer.
    type: Optional[TypeObjet] = None
    libelle: Optional[TexteCourt] = None
    quantite: Optional[int] = None
    reference: Optional[TexteCourt] = None
    remis_le: Optional[date] = None
    notes: Optional[str] = None

    #  ⚠️ Ce qui reste HORS de ce schéma, et c'est délibéré : `statut` et
    #  `rendu_le`. Un retour se prononce par `POST …/retour`, qui pose les deux
    #  ensemble. Les ouvrir ici donnerait deux chemins pour le même fait — dont un
    #  capable de dire « rendu » sans date, ou une date sans le statut.


class RetourObjet(CorpsRecu):
    rendu_le: Optional[date] = None
    perdu: bool = False

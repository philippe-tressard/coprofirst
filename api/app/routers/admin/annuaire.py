"""Admin — Annuaire public, composition du conseil syndical et du syndic.

Extrait de `admin.py` (2057 lignes) le 06/08/2026, sans modification de logique.
Voir `__init__.py` pour la règle de découpage.
"""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, computed_field
from sqlmodel import Session, select

from app.auth.deps import get_current_user, require_cs_or_admin
from app.database import get_session
from app.models.core import (
    AgCsInfo,
    ConfigSite,
    MembreCS,
    MembreSyndic,
    SyndicInfo,
    Utilisateur,
)
from app.schemas_communs import CorpsRecu, TexteCourt
from app.schemas_libelles_langue import LibellesDansLaLangue
from app.utils.annuaire import (
    exiger_un_telephone,
    membres_du_conseil,
    membres_du_syndic,
    plus_d_un,
    rapprochement,
    rapprocher_les_saisies,
    reconcilier_membres,
)
from app.utils.etages import etage_label
from app.utils.langue import langue_de_la_requete
from app.utils.syndic import nom_du_syndic, source_du_nom

router = APIRouter()


# ── Annuaire public ──────────────────────────────────────────────────────────
#
#  Typé le 04/11/2026 (#2505) : le contrat le déclarait `{}`, et l'app iOS le
#  décodait champ par champ d'après le front. Les schémas déclarent EXACTEMENT ce
#  que `utils/annuaire` rendait déjà, plus les règles d'affichage servies — aucune
#  donnée personnelle de plus : `nom_affiche`, `etage_libelle` et `telephones` se
#  déduisent de champs déjà rendus, sous le même droit (tout résident connecté).


class MembreConseilLu(BaseModel):
    """Un membre du conseil syndical, tel que l'annuaire des résidents le montre."""

    id: int
    genre: str
    prenom: str
    nom: str
    #: « Prénom NOM » — `utils/noms.nom_affiche`, la civilité à part (`genre`).
    nom_affiche: str
    batiment_id: Optional[int] = None
    #: Le NUMÉRO du bâtiment (« A »), pas son libellé.
    batiment_nom: Optional[str] = None
    etage: Optional[int] = None
    #: « RDC », « 2ème étage » — `""` sans étage (`utils/etages.etage_label`).
    etage_libelle: str
    est_gestionnaire_site: bool
    est_president: bool
    photo_url: Optional[str] = None


class MembreSyndicLu(BaseModel):
    """Un interlocuteur du syndic, tel que l'annuaire des résidents le montre."""

    id: int
    genre: str
    prenom: str
    nom: str
    nom_affiche: str
    fonction: Optional[str] = None
    email: Optional[str] = None
    telephone: Optional[str] = None
    #: Les numéros du champ, découpés sur les virgules (`utils/telephones`).
    telephones: list[str]
    est_principal: bool
    photo_url: Optional[str] = None


class ConseilLu(BaseModel):
    ag_annee: Optional[int] = None
    #: La date de l'AG qui a élu le conseil, ISO.
    ag_date: Optional[str] = None
    #: Classés comme l'écran les montre : bâtiment, civilité, puis nom.
    membres: list[MembreConseilLu]


class SyndicLu(BaseModel):
    #: Celui du contrat désigné, sinon la saisie ; `""` si ni l'un ni l'autre.
    nom_syndic: str
    nom_syndic_source: Literal["contrat", "saisie", "aucune"]
    adresse: str
    site_web: Optional[str] = None
    membres: list[MembreSyndicLu]


class AnnuaireLu(BaseModel):
    """L'annuaire des résidents : le conseil, le syndic, le groupe WhatsApp."""

    cs: ConseilLu
    syndic: SyndicLu
    whatsapp_url: Optional[str] = None


@router.get("/annuaire", response_model=AnnuaireLu)
def annuaire(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(get_current_user),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Équipe accessible à tous les résidents : membres CS + syndic depuis les tables dédiées."""
    # ── CS ──
    ag = session.exec(select(AgCsInfo)).first()
    #  La composition vient de `utils/annuaire` : elle était écrite ici ET dans
    #  la fiche d'accueil, à trente et une lignes identiques — et les deux avaient
    #  déjà divergé (#852). Le module dit sur quoi.
    cs_out = membres_du_conseil(session, langue=langue_de_la_requete(request))

    # ── Syndic ──
    syndic_info = session.exec(select(SyndicInfo)).first()
    syndic_membres_out = membres_du_syndic(session)

    return {
        "cs": {
            "ag_annee": ag.ag_annee if ag else None,
            "ag_date": ag.ag_date.isoformat() if (ag and ag.ag_date) else None,
            "membres": cs_out,
        },
        "syndic": {
            #  🔴 Le CONTRAT fait foi (#535) : le nom vivait ici en texte libre
            #  ET dans `syndic_contrat_id → ContratEntretien → Prestataire.nom`.
            #  Changer de syndic dans Prestataires ne mettait à jour ni cet
            #  écran ni la fiche arrivant. Une seule source désormais.
            "nom_syndic": nom_du_syndic(session),
            #  L'écran doit savoir si la saisie sert encore : un champ sans
            #  effet qui ne le dit pas fait corriger un texte que personne ne lit.
            "nom_syndic_source": source_du_nom(session),
            "adresse": syndic_info.adresse if syndic_info else "",
            "site_web": syndic_info.site_web if syndic_info else None,
            "membres": syndic_membres_out,
        },
        "whatsapp_url": (
            session.get(ConfigSite, "whatsapp_community_url") or ConfigSite(cle="", valeur="")
        ).valeur
        or None,
    }


# ── Annuaire CS — gestion (CS + admin) ──────────────────────────────────────
#
#  Typé le 05/11/2026 (#2522) : l'administration lit ce que les résidents lisent,
#  plus les champs de gestion (`ordre`, `user_id` et le nom de cet inscrit) —
#  `pour_administration` de `utils/annuaire`. Les écritures rendent la composition ENREGISTRÉE : le lien
#  à un inscrit et le logement que le serveur vient de rapprocher s'y lisent.


class ChampsDeGestion(BaseModel):
    """Ce que l'administration lit d'une fiche en plus des résidents."""

    ordre: int
    user_id: Optional[int] = None
    #: « Prénom NOM » du compte lié : la fiche peut en porter un autre (#4386).
    inscrit_nom_affiche: Optional[str] = None
    #: Elle n'en porte plus ni le prénom ni le nom. Rendu aussi par le `PUT` : la question posée
    #: à la frappe (`/annuaire/rapprochement`) peut être restée sans réponse.
    lien_a_revoir: bool = False


class MembreConseilAdmin(ChampsDeGestion, MembreConseilLu):
    pass


class MembreSyndicAdmin(ChampsDeGestion, MembreSyndicLu):
    pass


class CompositionConseil(ConseilLu):
    """`GET /admin/annuaire/cs` : le conseil dans l'ordre fixé par l'administration."""

    #: `""` quand aucun lien n'est posé — jamais `None` ici.
    whatsapp_url: str
    membres: list[MembreConseilAdmin]


class InfoSyndicAdmin(SyndicLu):
    """`GET /admin/annuaire/syndic` : le nom vient du CONTRAT quand il y en a un (#535)."""

    membres: list[MembreSyndicAdmin]


class ConseilEnregistre(CompositionConseil):
    ok: bool = True


class SyndicEnregistre(InfoSyndicAdmin):
    ok: bool = True


class Rapprochement(LibellesDansLaLangue):
    """Ce qu'un nom saisi désigne (`utils/annuaire.rapprochement`)."""

    #: Le seul inscrit de ce nom et de ce prénom — aucun si l'appel ne donne pas le prénom.
    user_id: Optional[int] = None
    #: « Prénom NOM » de cet inscrit.
    inscrit_nom_affiche: Optional[str] = None
    #: La fiche est déjà liée à un compte (`user_id` de la demande) dont elle ne porte plus ni
    #: le prénom ni le nom : à confirmer avant d'enregistrer (#4386).
    lien_a_revoir: bool = False
    batiment_id: Optional[int] = None
    #: Le NUMÉRO du bâtiment (« A »).
    batiment_nom: Optional[str] = None
    etage: Optional[int] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def etage_libelle(self) -> str:
        """« RDC », « 2ème étage » — comme la fiche du membre (#2633)."""
        return etage_label(self.etage, suffixe=True, langue=self._langue)


@router.get("/annuaire/rapprochement", response_model=Rapprochement)
def rapprocher_un_nom(
    nom: str,
    prenom: Optional[str] = None,
    localiser: bool = True,
    user_id: Optional[int] = None,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le nom qu'on saisit dans une fiche : l'inscrit qu'il désigne avec le prénom, et son
    logement. `user_id` : l'inscrit auquel la fiche est déjà liée.

    L'écran le montre dès la frappe ; le `PUT` applique la même règle à ce qu'il
    reçoit — l'app iOS n'a rien à rapprocher elle-même (#2522).
    """
    return Rapprochement.model_validate(
        rapprochement(session, nom, prenom, localiser=localiser, lie=user_id)
    ).dans_la_langue(langue_de_la_requete(request))


class LienDuMembreIn(CorpsRecu):
    """Le lien d'une fiche à un inscrit, tel que l'écran l'envoie."""

    user_id: Optional[int] = None
    #: Le conseil vient de délier cette fiche : `user_id` absent est voulu, le serveur ne
    #: cherche pas d'inscrit (#4386). Faux par défaut : une app publiée ne l'envoie pas.
    lien_retire: bool = False


class MembreCSIn(LienDuMembreIn):
    #  🔴 L'IDENTIFIANT, ajouté le 31/08/2026. Le front le renvoyait DÉJÀ — il
    #  repasse la liste telle que le GET la lui a donnée — et ce schéma le jetait
    #  en silence. Sans lui, le PUT ne peut pas savoir qui est qui, et il ne lui
    #  reste qu'à tout supprimer puis tout recréer. Voir `put_composition_cs`.
    id: Optional[int] = None
    genre: TexteCourt
    prenom: TexteCourt
    nom: TexteCourt
    batiment_id: Optional[int] = None
    etage: Optional[int] = None
    est_president: bool = False


class CompositionCSIn(CorpsRecu):
    ag_annee: Optional[int] = None
    ag_date: Optional[TexteCourt] = None  # ISO "YYYY-MM-DD" ou None
    whatsapp_url: Optional[str] = None
    membres: list[MembreCSIn] = []


@router.get("/annuaire/cs", response_model=CompositionConseil)
def get_composition_cs(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _composition_cs(session, langue_de_la_requete(request))


def _composition_cs(session: Session, langue: str) -> dict:
    ag = session.exec(select(AgCsInfo)).first()
    return {
        "ag_annee": ag.ag_annee if ag else None,
        "ag_date": ag.ag_date.isoformat() if (ag and ag.ag_date) else None,
        "whatsapp_url": (
            session.get(ConfigSite, "whatsapp_community_url") or ConfigSite(cle="", valeur="")
        ).valeur
        or "",
        #  La composition vient de `utils/annuaire`, comme pour l'écran des
        #  résidents six lignes plus haut. Elle était REFAITE ici — avec son
        #  propre cache de bâtiments et sa propre écriture de la règle du
        #  gestionnaire de site — dans le fichier même qui importe la fonction
        #  et qui explique pourquoi elle existe (#779, 18/09/2026).
        "membres": membres_du_conseil(session, pour_administration=True, langue=langue),
    }


@router.put("/annuaire/cs", response_model=ConseilEnregistre)
def put_composition_cs(
    body: CompositionCSIn,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    if plus_d_un(body.membres, "est_president"):
        raise HTTPException(400, "Il ne peut y avoir qu'un seul président du Conseil Syndical.")

    # Upsert AgCsInfo
    from datetime import date as date_type

    ag = session.exec(select(AgCsInfo)).first()
    if ag is None:
        ag = AgCsInfo()
        session.add(ag)
    ag.ag_annee = body.ag_annee
    ag.ag_date = date_type.fromisoformat(body.ag_date) if body.ag_date else None

    # WhatsApp URL
    wa_cfg = session.get(ConfigSite, "whatsapp_community_url")
    if wa_cfg is None:
        wa_cfg = ConfigSite(cle="whatsapp_community_url", valeur="")
        session.add(wa_cfg)
    wa_cfg.valeur = body.whatsapp_url or ""

    #  ── RÉCONCILIER, et surtout pas remplacer ────────────────────────────
    #
    #  🔴 Ce bloc supprimait les sept lignes et les recréait à chaque
    #  enregistrement (31/08/2026) : *« je n'ai modifié que Christine VERDIÈRE
    #  et ça a ajouté tous les membres du CS qui n'ont pas été modifiés »*. La
    #  règle vit dans `utils/annuaire.reconcilier_membres`, prise aussi par le
    #  syndic — qui avait gardé le remplacement jusqu'au 09/10/2026.
    rapprocher_les_saisies(session, MembreCS, body.membres, localiser=True)
    reconcilier_membres(session, MembreCS, body.membres)

    session.commit()
    return {"ok": True, **_composition_cs(session, langue_de_la_requete(request))}


# ── Annuaire Syndic — gestion (CS + admin) ──────────────────────────────────


class MembreSyndicIn(LienDuMembreIn):
    #  L'identifiant, comme `MembreCSIn` : sans lui le PUT ne sait pas qui est
    #  qui et recrée tout le monde (09/10/2026, voir `reconcilier_membres`).
    id: Optional[int] = None
    genre: TexteCourt
    prenom: TexteCourt
    nom: TexteCourt
    fonction: Optional[TexteCourt] = None
    email: Optional[TexteCourt] = None
    telephone: Optional[TexteCourt] = None
    est_principal: bool = False


class SyndicIn(CorpsRecu):
    nom_syndic: TexteCourt = ""
    adresse: TexteCourt = ""
    site_web: Optional[TexteCourt] = None
    membres: list[MembreSyndicIn] = []


@router.get("/annuaire/syndic", response_model=InfoSyndicAdmin)
def get_syndic_info(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    return _info_syndic(session)


def _info_syndic(session: Session) -> dict:
    syndic = session.exec(select(SyndicInfo)).first()
    return {
        "nom_syndic": nom_du_syndic(session),
        "nom_syndic_source": source_du_nom(session),
        "adresse": syndic.adresse if syndic else "",
        "site_web": syndic.site_web if syndic else None,
        "membres": membres_du_syndic(session, pour_administration=True),
    }


@router.put("/annuaire/syndic", response_model=SyndicEnregistre)
def put_syndic_info(
    body: SyndicIn,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    exiger_un_telephone(body.membres)
    if plus_d_un(body.membres, "est_principal"):
        raise HTTPException(400, "Il ne peut y avoir qu'un seul interlocuteur principal du syndic.")
    # Upsert SyndicInfo
    syndic = session.exec(select(SyndicInfo)).first()
    if syndic is None:
        syndic = SyndicInfo()
        session.add(syndic)
    #  🔴 La saisie n'écrase PAS le repli quand le contrat fait foi (#535).
    #
    #  L'écran désactive le champ dans ce cas, et renvoie donc la valeur qu'il a
    #  reçue — celle du CONTRAT. L'enregistrer ici remplacerait la saisie
    #  d'origine par le nom du contrat : le repli cesserait d'être un repli, et
    #  retirer le contrat plus tard ferait réapparaître une valeur qui n'a jamais
    #  été saisie.
    #
    #  ⚠️ La règle vit ICI et pas dans l'écran : un second écran, ou un appel
    #  direct, contournerait un garde posé côté front. C'est le serveur qui
    #  décide de ce qu'il écrit.
    if source_du_nom(session) != "contrat":
        syndic.nom_syndic = body.nom_syndic
    syndic.adresse = body.adresse
    syndic.site_web = body.site_web

    #  Réconcilier, jamais remplacer : un membre inchangé garde son `cree_le`,
    #  et le fil n'annonce que les vraies arrivées (09/10/2026).
    rapprocher_les_saisies(session, MembreSyndic, body.membres, localiser=False)
    reconcilier_membres(session, MembreSyndic, body.membres)

    session.commit()
    return {"ok": True, **_info_syndic(session)}

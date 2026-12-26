"""Router prestataires & contrats d'entretien.

⚠️ Les RELEVÉS DE COMPTEURS et leur configuration vivent dans `compteurs.py`.
Ils partagent le préfixe d'URL `/prestataires` — l'écran est le même onglet, et
déplacer les routes aurait cassé les liens et le client TypeScript pour un gain
nul. Ce qui les sépare est le SUJET : un relevé d'eau ne parle ni d'un
prestataire ni d'un contrat, il parle d'un compteur. Coupé le 29/08/2026, la
modularité (rang 1) refusant que ce fichier grossisse encore.
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
import json


from sqlmodel import Session, select

#  ⚠️ `get_current_user` n'est plus importé : il ne servait qu'à `list_devis`,
#  le SEUL endpoint de ce router ouvert à tous les comptes (les résidents y
#  voyaient les devis marqués `affichable`). Tous ceux qui restent exigent le
#  rôle CS ou admin — la page qu'ils servent leur est réservée (#603).
from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.utils.limiter import LIMITE_APPEL_FACTURE, limiter
from app.utils.perimetres.arbre import (
    batiments_cibles,
    perimetre_cible_json,
)
from app.models.core import (
    ContratEntretien,
    NotationPrestataire,
    Prestataire,
    Utilisateur,
)


from app.utils.equipements import AUTRE, exiger_equipement
from app.utils.noms import nom_auteur
from app.utils.recuperer import ou_rien, precharger
from app.utils.assiste_ia import marquer
from app.utils.recuperer import ou_404
from app.routers.prestataires_lecture import (
    lire_contrat,
    lire_contrats,
    lire_prestataire,
    lister_contrats,
    lister_prestataires,
)
from app.routers.prestataires_schemas import (
    ContratRead,
    PrestataireCreate,
    PrestataireRead,
    PrestataireUpdate,
    SyntheseProposee,
)
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.carnet_entretien import type_equipement_resolu
from app.utils.langue import langue_de_la_requete
from app.utils.notes_prestataires import etat_de_note, note_moyenne
from app.utils.remplacement_contrat import verifier_remplacement

router = APIRouter(prefix="/prestataires", tags=["prestataires"])


# ── Prestataires ─────────────────────────────────────────────────────────────


@router.get("", response_model=list[PrestataireRead])
def list_prestataires(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    return lister_prestataires(session, archivees=False)


@router.post("", response_model=PrestataireRead, status_code=201)
def create_prestataire(
    body: PrestataireCreate,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    data = body.model_dump(exclude={"contacts"})
    if body.contacts is not None:
        data["contacts_json"] = json.dumps(
            [c.model_dump() for c in body.contacts], ensure_ascii=False
        )
    p = Prestataire(**data)
    session.add(p)
    session.commit()
    session.refresh(p)
    return lire_prestataire(session, p)


@router.patch("/{p_id}", response_model=PrestataireRead)
def update_prestataire(
    p_id: int,
    body: PrestataireUpdate,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    p = ou_404(session, Prestataire, p_id, "Prestataire")
    #  `assiste_ia` à part : `marquer` ne l'écrit que dans un sens (#1327).
    data = body.model_dump(exclude_unset=True, exclude={"contacts", "assiste_ia"})
    marquer(p, body)
    if "contacts" in body.model_fields_set:
        data["contacts_json"] = json.dumps(
            [c.model_dump() for c in (body.contacts or [])], ensure_ascii=False
        )
    for k, v in data.items():
        setattr(p, k, v)
    session.add(p)
    session.commit()
    session.refresh(p)
    return lire_prestataire(session, p)


#  📦 Archiver et ressortir : `prestataires_archivage.py` (#1538). C'était un
#  `DELETE` qui ne supprimait rien — trois mots pour un geste.


# ── Contrats d'entretien ──────────────────────────────────────────────────────


class ContratCreate(CorpsRecu):
    copropriete_id: int
    #: Le PÉRIMÈTRE couvert — des codes de l'arbre, `["bat:3"]`, `["parking"]`…
    #: C'est la seule chose que l'écran saisit depuis le 10/09/2026 ;
    #: `batiment_id` en est déduit par `_deriver_batiment` et n'est plus reçu.
    perimetre_cible: Optional[list[str]] = None
    prestataire_id: int
    #: Le code d'un équipement proposé à la saisie (`utils/equipements`, #2442).
    type_equipement: TexteCourt = AUTRE
    libelle: TexteCourt
    numero_contrat: Optional[TexteCourt] = None
    date_debut: date
    duree_initiale_valeur: Optional[int] = None
    duree_initiale_unite: Optional[str] = None  # "mois" ou "ans"
    frequence_type: Optional[str] = None  # "semaines", "mois", "fois_par_an"
    frequence_valeur: Optional[int] = None
    prochaine_visite: Optional[date] = None
    notes: Optional[str] = None
    document_id: Optional[int] = None
    #: Résilié, et remplacé par un autre contrat — `utils/remplacement_contrat`.
    resilie_le: Optional[date] = None
    remplace_par_id: Optional[int] = None


@router.get("/contrats", response_model=list[ContratRead])
def list_contrats(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return lister_contrats(
        session, archivees=False, lecteur=user, langue=langue_de_la_requete(request)
    )


def _contrat_a_synthetiser(session: Session, c_id: int, lecteur: Utilisateur) -> ContratEntretien:
    """Le contrat — ou le refus d'une synthèse qui n'aurait pas de sens."""
    from app.utils.synthese_disponibilite import synthese_disponible

    contrat = ou_404(session, ContratEntretien, c_id, "Contrat")
    if not synthese_disponible(session, contrat, lecteur):
        raise HTTPException(
            400,
            "L'assistant n'est pas configuré, ou ce contrat n'a pas de document joint.",
        )
    return contrat


@router.post(
    "/contrats/{c_id}/synthese",
    response_model=SyntheseProposee,
    summary="Proposer la synthèse d'un contrat (CS/Admin)",
)
@limiter.limit(LIMITE_APPEL_FACTURE)
async def proposer_synthese(
    request: Request,
    c_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Rend une synthèse PROPOSÉE. N'enregistre rien.

    🔴 Le geste est manuel et il le reste : rien n'appelle ce point d'entrée
    sinon l'icône ✨ d'une carte de contrat, cliquée par un membre du conseil
    syndical. Aucune tâche planifiée, aucun appel à la création d'un contrat —
    chaque synthèse est facturée, et chacune doit être voulue.

    ⚠️ Le texte rendu remplit le champ « Synthèse » du formulaire d'édition, que
    le CS relit et enregistre lui-même. Écrire directement en base ferait du
    modèle l'auteur d'un document réglementaire (décret n° 2001-477).
    """
    from app.utils.synthese_contrat import ErreurLLM, synthetiser

    #  Le contrat et la règle se lisent dans le pool de fils, jamais sur la boucle (#3500).
    contrat = await run_in_threadpool(_contrat_a_synthetiser, session, c_id, user)
    try:
        texte, reserve = await synthetiser(session, contrat, demandeur=user)
    except ErreurLLM as exc:
        raise HTTPException(400, str(exc))
    return SyntheseProposee(synthese=texte, s_appuie_sur_reserve=reserve)


def _appliquer_perimetre(contrat: ContratEntretien, codes: Optional[list[str]]) -> None:
    """Pose le périmètre d'un contrat, et en DÉRIVE son bâtiment.

    🔴 Un seul point d'écriture pour `batiment_id`, et c'est ce qui empêche les
    deux colonnes de devenir deux vérités concurrentes. Le périmètre est la
    saisie ; le bâtiment est ce qu'on en déduit.

    ⚠️ **Un seul** bâtiment ciblé donne un identifiant ; zéro ou plusieurs
    donnent `NULL`. Un contrat qui couvre deux bâtiments n'en désigne aucun —
    choisir « le premier » produirait une réponse plausible et fausse, celle
    dont ce dépôt se méfie le plus.
    """
    if codes is None:
        return
    contrat.perimetre_cible = perimetre_cible_json(codes)
    vises = batiments_cibles(codes or [])
    contrat.batiment_id = next(iter(vises)) if len(vises) == 1 else None


def _resoudre_equipement(session: Session, contrat: ContratEntretien) -> None:
    """« autre » s'enregistre sous la spécialité du prestataire — le choix réel reste.

    Le formulaire le faisait avant d'envoyer (`typeEquipementDuContrat`, retiré du
    front le 04/11/2026, #2507) : la règle vit au serveur, que l'app iOS appelle
    aussi. Un équipement choisi n'est jamais remplacé.
    """
    prest = ou_rien(session, Prestataire, contrat.prestataire_id)
    contrat.type_equipement = type_equipement_resolu(contrat, prest.specialite if prest else None)


@router.post("/contrats", response_model=ContratRead, status_code=201)
def create_contrat(
    body: ContratCreate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    exiger_equipement(session, body.type_equipement, "contrat")
    donnees = body.model_dump()
    codes = donnees.pop("perimetre_cible", None)
    c = ContratEntretien(**donnees)
    verifier_remplacement(session, c, c.resilie_le, c.remplace_par_id)
    _resoudre_equipement(session, c)
    _appliquer_perimetre(c, codes or [])
    session.add(c)
    session.commit()
    session.refresh(c)
    return lire_contrat(session, c, lecteur=user, langue=langue_de_la_requete(request))


@router.patch("/contrats/{c_id}", response_model=ContratRead)
def update_contrat(
    c_id: int,
    body: ContratCreate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    c = ou_404(session, ContratEntretien, c_id, "Contrat")
    modifications = body.model_dump(exclude_unset=True)
    codes = modifications.pop("perimetre_cible", None)
    #  Seul un équipement qui CHANGE se juge : un contrat dont l'équipement a été
    #  retiré depuis reste modifiable sans qu'on lui en choisisse un autre (#2442).
    if modifications.get("type_equipement", c.type_equipement) != c.type_equipement:
        exiger_equipement(session, modifications["type_equipement"], "contrat")
    #  Le remplacement se juge sur ce que le contrat SERA : la date et le renvoi
    #  voyagent ensemble, l'un sans l'autre est refusé (`utils/remplacement_contrat`).
    verifier_remplacement(
        session,
        c,
        modifications.get("resilie_le", c.resilie_le),
        modifications.get("remplace_par_id", c.remplace_par_id),
    )
    for k, v in modifications.items():
        setattr(c, k, v)
    _resoudre_equipement(session, c)
    _appliquer_perimetre(c, codes)
    session.add(c)
    session.commit()
    session.refresh(c)
    return lire_contrat(session, c, lecteur=user, langue=langue_de_la_requete(request))


# ── Notations : dans `prestataires_notations` (module à part, modularité, 15/11/2026) ──
from app.routers.prestataires_notations import router as _notations_router  # noqa: E402
from app.routers.prestataires_notations import (  # noqa: E402,F401  (ré-exporté : les tests et `main` le lisent ici)
    NotationCreate,
    NotationRead,
    NotationUpdate,
    create_notation,
    delete_notation,
    list_notations,
    update_notation,
)


@router.get("/synthese/{p_id}")
def get_prestataire_synthese(
    p_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Synthèse complète d'un prestataire pour le reporting CS."""
    p = ou_404(session, Prestataire, p_id, "Prestataire")

    contrats = session.exec(
        select(ContratEntretien).where(
            ContratEntretien.prestataire_id == p_id,
            ContratEntretien.actif == True,  # noqa: E712
        )
    ).all()
    notations = session.exec(
        select(NotationPrestataire)
        .where(NotationPrestataire.prestataire_id == p_id)
        .order_by(NotationPrestataire.cree_le.desc())
    ).all()

    note_moy = note_moyenne(sum(n.note for n in notations), len(notations))
    #  Les auteurs des avis, lus d'UNE requête : `ou_rien` les trouve ensuite dans la session
    #  (#3545, `api-scaffold` §4). La liste est GARDÉE tant que la boucle dure.
    auteurs = precharger(session, Utilisateur, [n.auteur_id for n in notations])
    notations_read = []
    for n in notations:
        auteur = ou_rien(session, Utilisateur, n.auteur_id)
        notations_read.append(
            {
                "id": n.id,
                "note": n.note,
                "etat": etat_de_note(n.note),
                "commentaire": n.commentaire,
                "contrat_id": n.contrat_id,
                "auteur_nom": nom_auteur(auteur),
                "cree_le": n.cree_le.isoformat(),
            }
        )

    del auteurs  # la boucle est finie : les lignes préchargées n'ont plus à être retenues
    prest_data = lire_prestataire(session, p).model_dump()
    return {
        **prest_data,
        "contrats": [
            lu.model_dump()
            for lu in lire_contrats(
                session, contrats, lecteur=user, langue=langue_de_la_requete(request)
            )
        ],
        "notations": notations_read,
        "note_moyenne": note_moy,
        "nb_notations": len(notations),
        "nb_contrats": len(contrats),
        "prochaines_visites": [
            {"contrat": c.libelle, "date": c.prochaine_visite.isoformat()}
            for c in contrats
            if c.prochaine_visite
        ],
    }


# Les avis : même routeur et même préfixe, module à part (modularité, `prestataires_notations`).
router.include_router(_notations_router)

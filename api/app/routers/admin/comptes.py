"""Admin — Validation des comptes en attente et appariement des accès.

Extrait de `admin.py` (2057 lignes) le 06/08/2026, sans modification de logique.
Voir `__init__.py` pour la règle de découpage.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session
from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas import UserRead
from app.schemas_arrivee import LotsDuNom
from app.schemas_communs import CorpsRecu
from app.utils import arrivee_declaree, lots_du_nom
from app.utils.aide_du_compte import rattacher_l_aide
from app.utils.nom_valide import confirmer
from app.utils.annonce_compte import Annonce, annonce_relance, annonce_validation
from app.utils.comptes import (
    REFUS,
    comptes_en_attente as lister_comptes_en_attente,
    est_en_attente,
    marquer_decide,
)
from typing import Any
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import ou_404
from app.utils.cloche import sonner_systeme
from app.utils.journal_securite import journaliser_securite

router = APIRouter()


# ── Gestion des comptes ──────────────────────────────────────────────────────


class CompteEnAttenteItem(BaseModel):
    """User en attente enrichi du nombre de lots trouvés dans l'import."""

    user: UserRead
    lots_prevus: int  # 0 = pas dans l'import Lots


class CompteTraiteResult(BaseModel):
    """Résultat de la validation / refus d'un compte."""

    user: UserRead
    auto_match: dict[str, Any] = {}
    #: La phrase que l'écran affiche — composée ici, lue par le site ET l'app iOS
    #: (#2522) : « Compte activé — 3 lot(s) résolu(s) automatiquement. ». Sur un
    #: refus : `None`, il n'y a rien à annoncer de plus que le refus.
    annonce: Annonce | None = None


class AutoMatchRelance(BaseModel):
    """`POST /admin/utilisateurs/{id}/auto-match` : l'appariement rejoué, et sa phrase."""

    ok: bool = True
    auto_match: dict[str, Any]
    annonce: Annonce


@router.get("/comptes-en-attente", response_model=list[UserRead])
def comptes_en_attente(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    #  La définition de « en attente » vit dans `utils/comptes.py`, et nulle part
    #  ailleurs : elle était écrite ici, dans la variante enrichie et dans le
    #  compteur du tableau de bord — trois fois la même erreur (#399).
    return lister_comptes_en_attente(session)


@router.get("/comptes-en-attente/enrichis", response_model=list[CompteEnAttenteItem])
def comptes_en_attente_enrichis(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Comptes en attente enrichis du nombre de lots trouvés dans l'import.
    Permet à l'admin de vérifier si un copropriétaire est bien dans le fichier Lots."""
    from app.utils.auto_match_service import count_lots_for_user

    users = lister_comptes_en_attente(session)
    return [
        CompteEnAttenteItem(
            user=UserRead.model_validate(u),
            lots_prevus=count_lots_for_user(u.nom, u.prenom, session),
        )
        for u in users
    ]


class CompteAction(CorpsRecu):
    action: str  # valider | refuser
    motif: str | None = None
    #: Les lignes du fichier, au seul nom de famille, que le conseil dit être à cette personne.
    #: Absent : l'écran ne les a pas montrées, et l'annonce le dit.
    import_ids: list[int] | None = Field(default=None, max_length=100)


@router.post("/comptes/{user_id}/traiter", response_model=CompteTraiteResult)
def traiter_compte(
    user_id: int,
    body: CompteAction,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    admin: Utilisateur = Depends(require_cs_or_admin),
):
    user = ou_404(session, Utilisateur, user_id, "Utilisateur")
    #  🔴 On ne traite que ce que la file propose (#2152) : un compte déjà décidé
    #  — validé, refusé, ou désactivé par l'administration — ne se rouvre pas ici,
    #  où le conseil syndical passe. Réactiver est `PATCH /admin/utilisateurs/{id}`,
    #  réservé à l'administrateur.
    if not est_en_attente(user):
        raise HTTPException(409, "Ce compte n'attend plus de décision.")
    if body.action == "valider":
        user.actif = True
        notif_titre = "Votre compte a été activé"
        notif_corps = "Bienvenue sur l'application de la résidence."
    elif body.action == "refuser":
        notif_titre = "Votre compte n'a pas pu être activé"
        notif_corps = body.motif or "Contactez le conseil syndical pour plus d'informations."
    else:
        raise HTTPException(400, "Action invalide (valider | refuser)")

    #  Les DEUX issues sont une décision. Le refus n'écrivait rien du tout : il
    #  envoyait un e-mail, laissait `actif` à False, et le compte remontait dans
    #  la file au chargement suivant — indéfiniment, sans qu'aucun écran ne
    #  puisse distinguer « refusé » de « jamais traité » (#399).
    marquer_decide(user, None if body.action == "valider" else REFUS)
    if body.action == "valider":
        confirmer(user)  # le conseil valide le nom qu'il lit
    if body.action == "refuser":
        arrivee_declaree.effacer_tout(session, user.id)

    sonner_systeme(
        session,
        "compte",
        destinataire_id=user.id,
        type="system",
        titre=notif_titre,
        corps=notif_corps,
    )
    session.add(user)

    # ── Email de confirmation au résident ─────────────────────────────────
    if user.email:
        from app.utils.email import send_email

        email_code = "compte_active" if body.action == "valider" else "compte_refuse"
        email_ctx: dict[str, Any] = {
            "destinataire": {"prenom": user.prenom, "nom": user.nom},
        }
        if body.action == "refuser" and body.motif:
            email_ctx["motif"] = body.motif
        background_tasks.add_task(
            send_email,
            code=email_code,
            to=user.email,
            context=email_ctx,
        )

    # Auto-match sur les 3 systèmes d'import dès qu'un compte est validé
    auto_match_result: dict[str, Any] = {}
    lots_confirmes: list[int] = []
    mandant_id: int | None = None  # délégation posée d'office (aidant)
    if body.action == "valider":
        from app.utils.auto_match_service import (
            auto_match_pour_utilisateur,
            notifier_gestionnaire_appariement,
        )

        auto_match_result = auto_match_pour_utilisateur(user, session)
        if body.import_ids is not None:
            #  Le conseil a vu les lots au seul nom de famille, et dit lesquels sont les siens.
            session.flush()
            confirmes = lots_du_nom.confirmer(session, user, body.import_ids)
            lots_confirmes = confirmes["lots"]
            auto_match_result["lots_resolus"] += len(lots_confirmes)
            auto_match_result["lots_a_confirmer"] = 0
            for badge in ("tc", "vigik"):
                auto_match_result[badge] += confirmes[badge]
        # Des accès ont pu être créés sans validation préalable : le
        # gestionnaire du site doit pouvoir le vérifier sans aller le chercher.
        notifier_gestionnaire_appariement(user, auto_match_result, background_tasks, session)

        fait = rattacher_l_aide(session, user, admin.id, background_tasks)
        if fait is not None:
            mandant_id = fait.pop("mandant_id", None)
            auto_match_result["aide_match"] = fait

    session.commit()
    #  Le geste qui OUVRE l'accès, et le conseil syndical le fait (#1548). Le
    #  motif d'un refus reste dehors : c'est un texte libre.
    journaliser_securite(
        "compte_valide" if body.action == "valider" else "compte_refuse",
        acteur_id=admin.id,
        cible_id=user.id,
    )
    if mandant_id is not None:
        #  Posée d'office ET active : l'aidant lit dès maintenant à la place de la personne aidée.
        journaliser_securite(
            "delegation_creee",
            acteur_id=admin.id,
            cible_id=mandant_id,
            detail=f"aidant={user.id} automatique",
        )
    _journaliser_les_lots(admin.id, user.id, lots_confirmes)
    session.refresh(user)
    return CompteTraiteResult(
        user=UserRead.model_validate(user),
        auto_match=auto_match_result,
        annonce=annonce_validation(auto_match_result, user) if body.action == "valider" else None,
    )


def _journaliser_les_lots(acteur_id: int, cible_id: int, lots: list[int]) -> None:
    if lots:
        journaliser_securite(
            "rattachement_nom",
            acteur_id=acteur_id,
            cible_id=cible_id,
            detail="lots " + ",".join(str(i) for i in lots),
        )


@router.get("/utilisateurs/{utilisateur_id}/lots-du-nom", response_model=LotsDuNom)
def lire_lots_du_nom(
    utilisateur_id: int,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Les lots que le nom de cette personne ne suffit pas à lui attribuer, et qui d'autre le
    porte : à confirmer."""
    compte = ou_404(session, Utilisateur, utilisateur_id, "Utilisateur")
    return lots_du_nom.proposer(session, compte, langue_de_la_requete(request))


class LotsDuNomConfirmes(CorpsRecu):
    import_ids: list[int] = Field(min_length=1, max_length=100)


@router.post("/utilisateurs/{utilisateur_id}/lots-du-nom/confirmer", response_model=LotsDuNom)
def confirmer_lots_du_nom(
    utilisateur_id: int,
    request: Request,
    body: LotsDuNomConfirmes,
    session: Session = Depends(get_session),
    conseil: Utilisateur = Depends(require_cs_or_admin),
):
    """Ces lots sont bien ceux de cette personne. Rend ceux qui restent proposés."""
    compte = ou_404(session, Utilisateur, utilisateur_id, "Utilisateur")
    lots = lots_du_nom.confirmer(session, compte, body.import_ids)["lots"]
    session.commit()
    _journaliser_les_lots(conseil.id, utilisateur_id, lots)
    return lots_du_nom.proposer(session, compte, langue_de_la_requete(request))


@router.post("/utilisateurs/{user_id}/auto-match", status_code=200, response_model=AutoMatchRelance)
def relancer_auto_match(
    user_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Rejoue le match automatique (lots, vigik, TC) pour un utilisateur déjà validé.
    Utile quand un import a été résolu après la validation du compte."""
    user = ou_404(session, Utilisateur, user_id, "Utilisateur")
    from app.utils.auto_match_service import auto_match_pour_utilisateur

    result = auto_match_pour_utilisateur(user, session)
    session.commit()
    return AutoMatchRelance(auto_match=result, annonce=annonce_relance(result, user))

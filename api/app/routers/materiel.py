"""« Matériel & clés » de l'Espace CS : le conseil et l'administration, et eux seuls (#4362).

Les règles vivent dans `utils/materiel` ; ce routeur dit à qui elles s'ouvrent et rend, après
chaque geste, l'objet tel qu'il est devenu : l'écran n'a rien à recalculer.

🔒 Tout est réservé (`require_cs_or_admin`) : qui a la clé de quoi, et où elle se range. Supprimer
pour de bon revient à l'administration, comme un badge ou un équipement.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlmodel import Session, col, select

from app.auth.deps import require_admin, require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.models.materiel import ObjetCommun
from app.routers.prestataires_archivage import Archivage
from app.utils.archivage import est_archivable
from app.utils.en_tete_fichier import en_tete_fichier
from app.utils.langue import langue_de_la_requete, langue_des_envois
from app.utils.liens import adresse_du_site, est_adresse_publique
from app.utils.limiter import LIMITE_RENDU_PDF, limiter
from app.utils.materiel import gestes
from app.utils.materiel.etiquettes import planche_pdf
from app.utils.materiel.lecture import historique, lire
from app.utils.materiel.schemas import (
    DetentionRead,
    Nature,
    ObjetCree,
    ObjetModifie,
    ObjetRead,
    Perte,
    Reapprovisionnement,
    Remise,
    RetoucheObjet,
    RetourPrevu,
    Sortie,
)
from app.utils.recuperer import ou_404, present_ou_404
from app.utils.retouche_photos import PHOTOS_MAX, TropDePhotos, retoucher

router = APIRouter(prefix="/materiel", tags=["materiel"])


def _rendu(
    session: Session, objet: ObjetCommun, user: Utilisateur, request: Optional[Request]
) -> ObjetRead:
    return lire(session, [objet], user, langue_de_la_requete(request))[0]


def _objets(session: Session, *, archivees: bool, nature: Optional[str] = None):
    requete = select(ObjetCommun).order_by(col(ObjetCommun.repere), col(ObjetCommun.id))
    if nature:
        requete = requete.where(ObjetCommun.nature == nature)
    return [
        o for o in session.exec(requete).all() if est_archivable("objet_commun", o) == archivees
    ]


# ── Lire ─────────────────────────────────────────────────────────────────────


@router.get("", response_model=list[ObjetRead])
def lister(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les clés, le matériel et les consommables en service, avec qui les a."""
    objets = _objets(session, archivees=False)
    return lire(session, objets, user, langue_de_la_requete(request))


@router.get("/archives", response_model=list[ObjetRead])
def lister_archives(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    objets = _objets(session, archivees=True)
    return lire(session, objets, user, langue_de_la_requete(request))


@router.get("/etiquettes.pdf", summary="Les étiquettes à découper, en PDF (CS/Admin)")
@limiter.limit(LIMITE_RENDU_PDF)
def etiquettes(
    request: Request,
    nature: Optional[Nature] = None,
    objet_id: Optional[int] = None,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Celles d'un objet, ou de tous ceux d'une nature."""
    if not est_adresse_publique(adresse_du_site()):
        raise HTTPException(
            409, "L'adresse publique du site n'est pas réglée : le QR code ne mènerait nulle part."
        )
    objets = (
        [ou_404(session, ObjetCommun, objet_id, "Clé ou matériel")]
        if objet_id is not None
        else _objets(session, archivees=False, nature=nature)
    )
    present_ou_404(objets or None, "Aucune étiquette à imprimer.")
    return Response(
        content=planche_pdf(objets, langue_des_envois(user)),
        media_type="application/pdf",
        headers=en_tete_fichier("etiquettes.pdf", mode="inline"),
    )


@router.get("/{objet_id}/historique", response_model=list[DetentionRead])
def lire_historique(
    objet_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Qui l'a eu avant, tant que la conservation le garde (`materiel/conservation`)."""
    ou_404(session, ObjetCommun, objet_id, "Clé ou matériel")
    return historique(session, objet_id, user, langue_de_la_requete(request))


# ── La fiche ─────────────────────────────────────────────────────────────────


@router.post("", response_model=ObjetRead, status_code=201)
def creer(
    body: ObjetCree,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _rendu(session, gestes.creer(session, body), user, request)


@router.patch("/{objet_id}", response_model=ObjetRead)
def modifier(
    objet_id: int,
    body: ObjetModifie,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _rendu(session, gestes.modifier(session, objet_id, body), user, request)


@router.post("/{objet_id}/photos", response_model=ObjetRead)
def retoucher_photos(
    objet_id: int,
    body: RetoucheObjet,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    objet = gestes.verrouiller(session, objet_id)
    try:
        retoucher(session, objet, body.ajouter, body.retirer)
    except TropDePhotos as exc:
        raise HTTPException(400, f"Pas plus de {PHOTOS_MAX} photos à cet endroit.") from exc
    return _rendu(session, objet, user, request)


@router.patch("/{objet_id}/archivage", status_code=204)
def archiver(
    objet_id: int,
    body: Archivage,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    gestes.archiver(session, objet_id, body.archivee)


@router.delete("/{objet_id}", status_code=204)
def supprimer(
    objet_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Définitif : l'historique et les photos partent avec. Aux Archives seulement."""
    gestes.supprimer(session, objet_id)


# ── Prendre, confier, rendre ─────────────────────────────────────────────────


@router.post("/{objet_id}/prendre", response_model=ObjetRead)
def prendre(
    objet_id: int,
    body: Sortie,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """« Je prends » : un exemplaire de sa place, ou des mains de qui l'avait."""
    return _rendu(session, gestes.prendre(session, objet_id, user, body), user, request)


@router.post("/{objet_id}/confier", response_model=ObjetRead)
def confier(
    objet_id: int,
    body: Remise,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _rendu(session, gestes.confier(session, objet_id, user, body), user, request)


@router.post("/prets/{detention_id}/rendre", response_model=ObjetRead)
def rendre(
    detention_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _rendu(session, gestes.rendre(session, detention_id, user), user, request)


@router.patch("/prets/{detention_id}", response_model=ObjetRead)
def changer_retour(
    detention_id: int,
    body: RetourPrevu,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Une autre date de retour ; `null` : garde permanente."""
    objet = gestes.changer_retour(session, detention_id, body.retour_prevu)
    return _rendu(session, objet, user, request)


# ── Le stock d'un consommable ────────────────────────────────────────────────


@router.post("/{objet_id}/consommer", response_model=ObjetRead)
def consommer(
    objet_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """« J'en prends » : un de moins en stock, sans retour attendu."""
    return _rendu(session, gestes.consommer(session, objet_id, user), user, request)


@router.post("/{objet_id}/reapprovisionner", response_model=ObjetRead)
def reapprovisionner(
    objet_id: int,
    body: Reapprovisionnement,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Ce qu'on ajoute au stock."""
    objet = gestes.reapprovisionner(session, objet_id, user, body.nombre)
    return _rendu(session, objet, user, request)


# ── La tournée ───────────────────────────────────────────────────────────────


@router.post("/{objet_id}/vu", response_model=ObjetRead)
def marquer_vu(
    objet_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _rendu(session, gestes.marquer_vu(session, objet_id, user), user, request)


@router.post("/{objet_id}/perdre", response_model=ObjetRead)
def perdre(
    objet_id: int,
    body: Perte,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    objet = gestes.perdre(session, objet_id, user, body.detention_id)
    return _rendu(session, objet, user, request)


@router.post("/{objet_id}/retrouver", response_model=ObjetRead)
def retrouver(
    objet_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _rendu(session, gestes.retrouver(session, objet_id, user), user, request)

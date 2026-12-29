"""Les fiches du conseil syndical : tout ce que l'application sait d'une personne ou d'un
lot, sur une page, et la recherche qui y mène (#3780).

Quatre lectures et trois exports, tous réservés au conseil syndical et à l'administrateur
(`require_cs_or_admin`, arbitré le 20/12/2026) — l'opérateur de la plateforme sans rôle
dans la copropriété n'ouvre aucune fiche. Aucune écriture : la fiche LIT, chaque donnée se
corrige sur son écran.

- 🔴 Aucune trace de consultation n'est tenue (arbitré le 20/12/2026).
- Un compte technique répond 404 à qui n'est pas administrateur : la réponse d'un compte
  absent, comme dans la liste des utilisateurs (#1985).
- Ce que la fiche montre et ne montre pas : l'en-tête de `fiches_schemas`.
"""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlmodel import Session, select

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Lot
from app.models.core import RoleUtilisateur, TypeLien, Utilisateur
from app.routers.admin import fiches_pdf
from app.routers.admin.fiches_annuaire import MOTIF_REFERENCE
from app.routers.admin.fiches_assemblage import fiche_lot, fiche_personne
from app.routers.admin.fiches_recherche import LOTS, PERSONNES, Criteres, rechercher
from app.routers.admin.fiches_sans_compte import fiche_sans_compte
from app.routers.admin.fiches_schemas import (
    FicheLot,
    FichePersonne,
    FicheSansCompte,
    ResultatRecherche,
)
from app.routers.admin.fiches_soi_schemas import MaFiche
from app.utils.limiter import LIMITE_RENDU_PDF, limiter
from app.utils import horloge
from app.utils.comptes import condition_hors_comptes_techniques
from app.utils.config_site import config_site
from app.utils.en_tete_fichier import en_tete_fichier
from app.utils.langue import langue_de_la_requete, langue_des_envois
from app.utils.liens import adresse_du_site, nom_site
from app.utils.logo import logo_televerse_png
from app.utils.palettes import CLE_PALETTE
from app.utils.plan.mes_niveaux import NiveauDeMesLots
from app.utils.recuperer import ou_404, present_ou_404

router = APIRouter(prefix="/fiches", tags=["fiches-conseil"])


def _compte(session: Session, compte_id: int, lecteur: Utilisateur) -> Utilisateur:
    """Le compte de la fiche — ou 404 : absent, ou technique pour un non-administrateur.

    Le filtre est celui de la liste des utilisateurs (`condition_hors_comptes_techniques`),
    et le refus celui d'un compte absent : `ou_404` reçoit `None` pour un compte écarté.
    """
    if lecteur.has_role(RoleUtilisateur.admin):
        return ou_404(session, Utilisateur, compte_id, "Utilisateur")
    visible = session.exec(
        select(Utilisateur.id).where(
            Utilisateur.id == compte_id, condition_hors_comptes_techniques()
        )
    ).first()
    return ou_404(session, Utilisateur, visible, "Utilisateur")


def _pdf(session: Session, html: str, nom: str) -> Response:
    """Le document rendu aux couleurs de la copropriété, servi en pièce à enregistrer."""
    pdf = fiches_pdf.generer_pdf(html, config_site(session).get(CLE_PALETTE))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers=en_tete_fichier(f"{nom}-{horloge.aujourd_hui():%Y-%m-%d}.pdf"),
    )


def pdf_d_une_personne(
    session: Session,
    fiche: FichePersonne | MaFiche,
    langue: str,
    nom: str,
    niveaux: list[NiveauDeMesLots] | None = None,
) -> Response:
    """La fiche d'une personne en PDF — celle que le conseil exporte, ou la sienne, avec les
    plans de ses lots."""
    html = fiches_pdf.html_fiche_personne(
        fiche,
        site_nom=nom_site(config_site(session).get("site_nom")),
        logo_png=logo_televerse_png(session),
        langue=langue,
        site_url=adresse_du_site(),
        niveaux=niveaux,
    )
    return _pdf(session, html, nom)


@router.get(
    "/recherche",
    response_model=ResultatRecherche,
    summary="Chercher une personne ou un lot par filtres combinés (CS/Admin)",
)
def chercher(
    request: Request,
    objet: Literal["personnes", "lots"] = PERSONNES,
    batiment: Optional[int] = None,
    etage: Optional[int] = None,
    nature: Optional[str] = None,
    lien: Optional[TypeLien] = None,
    bail: Optional[bool] = None,
    badge: Optional[bool] = None,
    a_verifier: bool = False,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    criteres = Criteres(
        objet=LOTS if objet == LOTS else PERSONNES,
        batiment=batiment,
        etage=etage,
        nature=nature or None,
        lien=lien.value if lien else None,
        bail=bail,
        badge=badge,
        a_verifier=a_verifier,
    )
    return rechercher(session, user, criteres, langue_de_la_requete(request))


@router.get(
    "/personnes/{compte_id}",
    response_model=FichePersonne,
    summary="La fiche d'une personne (CS/Admin)",
)
def lire_fiche_personne(
    compte_id: int,
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    compte = _compte(session, compte_id, user)
    return fiche_personne(session, compte, user, langue_de_la_requete(request))


@router.get("/personnes/{compte_id}/pdf", summary="La fiche d'une personne en PDF (CS/Admin)")
@limiter.limit(LIMITE_RENDU_PDF)
def exporter_fiche_personne(
    request: Request,
    compte_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    #  Dans la langue du compte qui le demande, comme le suivi des dossiers (#3298).
    langue = langue_des_envois(user)
    fiche = fiche_personne(session, _compte(session, compte_id, user), user, langue)
    return pdf_d_une_personne(session, fiche, langue, f"fiche-personne-{compte_id}")


def _sans_compte(
    session: Session, reference: str, lecteur: Utilisateur, langue: str
) -> FicheSansCompte:
    return present_ou_404(
        fiche_sans_compte(session, reference, lecteur, langue), "Personne introuvable"
    )


@router.get(
    "/sans-compte/{reference}",
    response_model=FicheSansCompte,
    summary="La fiche d'une personne sans compte (CS/Admin)",
)
def lire_fiche_sans_compte(
    request: Request,
    reference: str = Path(pattern=MOTIF_REFERENCE),
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    return _sans_compte(session, reference, user, langue_de_la_requete(request))


@router.get(
    "/sans-compte/{reference}/pdf",
    summary="La fiche d'une personne sans compte en PDF (CS/Admin)",
)
@limiter.limit(LIMITE_RENDU_PDF)
def exporter_fiche_sans_compte(
    request: Request,
    reference: str = Path(pattern=MOTIF_REFERENCE),
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    langue = langue_des_envois(user)
    html = fiches_pdf.html_fiche_sans_compte(
        _sans_compte(session, reference, user, langue),
        site_nom=nom_site(config_site(session).get("site_nom")),
        logo_png=logo_televerse_png(session),
        langue=langue,
    )
    return _pdf(session, html, f"fiche-sans-compte-{reference}")


@router.get("/lots/{lot_id}", response_model=FicheLot, summary="La fiche d'un lot (CS/Admin)")
def lire_fiche_lot(
    lot_id: int,
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    lot = ou_404(session, Lot, lot_id, "Lot")
    return fiche_lot(session, lot, user, langue_de_la_requete(request))


@router.get("/lots/{lot_id}/pdf", summary="La fiche d'un lot en PDF (CS/Admin)")
@limiter.limit(LIMITE_RENDU_PDF)
def exporter_fiche_lot(
    request: Request,
    lot_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    langue = langue_des_envois(user)
    lot = ou_404(session, Lot, lot_id, "Lot")
    html = fiches_pdf.html_fiche_lot(
        fiche_lot(session, lot, user, langue),
        site_nom=nom_site(config_site(session).get("site_nom")),
        logo_png=logo_televerse_png(session),
        langue=langue,
        site_url=adresse_du_site(),
    )
    return _pdf(session, html, f"fiche-lot-{lot.numero}")

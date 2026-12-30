"""Le stock de badges du conseil, et les réglages du parcours (#4370).

Les règles vivent dans `utils/demandes_acces/stock`. Le stock se corrige dans la liste des badges
(`parc`) : une ligne y porte son crayon et sa corbeille, en réserve comme en main.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session

from app.auth.deps import require_admin, require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Batiment
from app.models.core import Utilisateur
from app.utils.apercu_diffusion import ApercuCanal, apercu_email
from app.utils.demandes_acces import envoi, reglages, stock
from app.utils.demandes_acces.envoi_stock import CODE_COURRIEL, contexte_stock
from app.utils.demandes_acces.schemas import (
    AjoutStockIn,
    CodeEcarteOut,
    EntreeLueOut,
    LigneStockOut,
    ReglagesAcces,
    ReglagesAccesIn,
    StockOut,
)
from app.utils.langue import langue_de_la_requete
from app.utils.lecture import lire_objet
from app.utils.recuperer import ou_404
from app.utils.types_acces import TELECOMMANDE, VIGIK

router = APIRouter()


class StockAjoute(BaseModel):
    """Ce qui entre, ce qui est laissé de côté, et le stock tel qu'il est devenu."""

    entrees: list[EntreeLueOut]
    #: Vide quand la demande était « vérifier ».
    stock: Optional[StockOut] = None


def _stock(session: Session, langue: str) -> StockOut:
    lignes = stock.lignes(session, langue=langue)
    return StockOut(
        lignes=[lire_objet(LigneStockOut, li, type=li.type_acces) for li in lignes],
        total_vigik=sum(li.nombre for li in lignes if li.type_acces == VIGIK.cle),
        a_initialiser=any(not li.compte and not li.sans_batiment for li in lignes),
        dernier_envoi_le=stock.dernier_envoi(session),
    )


@router.get("/stock", response_model=StockOut)
def lire_le_stock(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _stock(session, langue_de_la_requete(request))


def _exiger_les_cases(session: Session, body: AjoutStockIn) -> None:
    """Chaque case désigne une ligne de stock qui existe, une fois."""
    par_batiment = reglages.lire(session).stock_vigik == reglages.PAR_BATIMENT
    vues: set[stock.Cle] = set()
    for entree in body.entrees:
        cle = (entree.type, entree.batiment_id)
        if cle in vues:
            raise HTTPException(422, "Chaque bâtiment n'a qu'une case")
        vues.add(cle)
        if entree.batiment_id is None:
            if entree.type == VIGIK.cle and par_batiment:
                raise HTTPException(422, "Précisez le bâtiment de ces Vigik")
            continue
        if entree.type == TELECOMMANDE.cle or not par_batiment:
            raise HTTPException(422, "Ce stock est commun à toute la copropriété")
        ou_404(session, Batiment, entree.batiment_id, "Bâtiment")


@router.post("/stock", response_model=StockAjoute)
def ajouter_au_stock(
    body: AjoutStockIn,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les codes en réserve entrent au registre ; une case vide note 0.

    Avec `verifier`, rien ne s'enregistre : la réponse dit ce qui serait laissé de côté.
    """
    _exiger_les_cases(session, body)
    langue = langue_de_la_requete(request)
    cases = [(e.type, e.batiment_id, e.codes) for e in body.entrees]
    entrees = stock.analyser(session, cases, langue=langue)
    lues = [
        EntreeLueOut(
            type=e.type_acces,
            batiment_id=e.batiment_id,
            nouveaux=e.nouveaux,
            ecartes=[lire_objet(CodeEcarteOut, x) for x in e.ecartes],
        )
        for e in entrees
    ]
    if body.verifier:
        return StockAjoute(entrees=lues)
    stock.ajouter(session, entrees)
    session.commit()
    return StockAjoute(entrees=lues, stock=_stock(session, langue))


# ── Envoyer le stock au syndic ───────────────────────────────────────────────


@router.get("/stock/apercu", response_model=ApercuCanal)
def apercu_du_stock(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Le courriel tel qu'il partira : le stock complet, sans aucun nom."""
    return apercu_email(
        session,
        code_modele=CODE_COURRIEL,
        contexte=contexte_stock(session),
        destinataires=envoi.destinataires(session),
        lecteur=user,
    )


@router.post("/stock/envoi", response_model=StockOut)
def envoyer_le_stock(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le stock complet part au syndic, à tout moment, pour une commande groupée."""
    from app.utils.email import send_email

    syndic = envoi.exiger_possible(session)
    ctx = contexte_stock(session)
    envoi.exiger_parti(
        asyncio.run(
            send_email(
                code="badge_stock_syndic",
                to=syndic.email,
                context=ctx,
                session=session,
                destinataire_id=syndic.user_id,
            )
        )
    )
    stock.noter_envoi(session)
    session.commit()
    return _stock(session, langue_de_la_requete(request))


# ── Les réglages ─────────────────────────────────────────────────────────────


def _reglages(session: Session) -> ReglagesAcces:
    lus = reglages.lire(session)
    return ReglagesAcces(
        prix_vigik_centimes=lus.prix[VIGIK.cle],
        prix_telecommande_centimes=lus.prix[TELECOMMANDE.cle],
        site_vigik=lus.site[VIGIK.cle],
        site_telecommande=lus.site[TELECOMMANDE.cle],
        stock_vigik=lus.stock_vigik,
        seuil=lus.seuil,
    )


@router.get("/reglages", response_model=ReglagesAcces)
def lire_les_reglages(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    return _reglages(session)


@router.put("/reglages", response_model=ReglagesAcces)
def regler(
    body: ReglagesAccesIn,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Prix facturés, sites de gestion, stock par bâtiment ou commun, seuil d'alerte."""
    reglages.ecrire(
        session,
        reglages.Reglages(
            prix={
                VIGIK.cle: body.prix_vigik_centimes,
                TELECOMMANDE.cle: body.prix_telecommande_centimes,
            },
            site={VIGIK.cle: body.site_vigik, TELECOMMANDE.cle: body.site_telecommande},
            stock_vigik=body.stock_vigik,
            seuil=body.seuil,
        ),
    )
    session.flush()
    stock.apres_mouvement(session)
    session.commit()
    return _reglages(session)

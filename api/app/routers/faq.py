"""Router FAQ — lecture publique, CRUD réservé CS/Admin."""

from datetime import datetime
from app.utils import horloge
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, computed_field
from sqlalchemy import distinct
from sqlmodel import Session, select

from app.auth.deps import est_moderateur, get_current_user, require_cs_or_admin
from app.database import get_session
from app.models.core import FaqItem, Utilisateur
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.demandes_acces import prix_faq, reglages
from app.utils.faq_categories import categorie_lue_par, libelle_categorie_faq
from app.utils.lecture import lire_objet
from app.utils.recuperer import ou_404, present_ou_404

router = APIRouter(prefix="/faq", tags=["faq"])


# ── Schémas ────────────────────────────────────────────────────────────────


class FaqItemCreate(CorpsRecu):
    categorie: TexteCourt
    question: str
    reponse: str
    ordre: int = 0


class FaqItemUpdate(CorpsRecu):
    categorie: Optional[TexteCourt] = None
    question: Optional[str] = None
    reponse: Optional[str] = None
    ordre: Optional[int] = None
    actif: Optional[bool] = None


class FaqReorderItem(CorpsRecu):
    id: int
    ordre: int


class FaqCategoryRename(CorpsRecu):
    old_name: TexteCourt
    new_name: TexteCourt


class FaqItemRead(BaseModel):
    id: int
    categorie: str
    question: str
    #: Telle qu'elle se lit : les prix réglés y sont écrits (`prix_faq`, #4370).
    reponse: str
    #: Telle qu'elle s'écrit, avec `{prix_vigik}` : ce que le rédacteur modifie. Servie à lui seul.
    reponse_source: Optional[str] = None
    ordre: int
    actif: bool
    cree_le: datetime
    mis_a_jour_le: datetime

    class Config:
        from_attributes = True

    @computed_field
    @property
    def categorie_libelle(self) -> str:
        """Le libellé affiché de la catégorie — la règle du serveur (#2506), que le
        site et l'app iOS lisent : « 📋 Copropriétaire bailleur »."""
        return libelle_categorie_faq(self.categorie)


class GestesFaq(BaseModel):
    """`GET /faq/gestes` — ce que CE lecteur peut faire de la FAQ (#2654).

    `peut_rediger` ouvre tout ce que l'écran offre au rédacteur : créer, modifier,
    retirer, réorganiser une entrée, renommer une catégorie, lire les entrées
    inactives. Ces routes prennent toutes `require_cs_or_admin`."""

    peut_rediger: bool


class FaqRenommage(BaseModel):
    """`PATCH /faq/categories/rename` — combien d'entrées, sous quel nom."""

    count: int
    new_name: str


def creer_entree(session: Session, body: FaqItemCreate) -> FaqItem:
    """Crée une entrée — la seule écriture d'une entrée neuve : la route ci-dessous
    et la publication d'une réponse au règlement (`routers/reglement`) l'appellent."""
    item = FaqItem(**body.model_dump())
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def _lues(session: Session, items: list[FaqItem], *, source: bool) -> list[FaqItemRead]:
    prix = reglages.lire(session).prix
    return [
        lire_objet(
            FaqItemRead,
            i,
            reponse=prix_faq.afficher(i.reponse, prix),
            reponse_source=i.reponse if source else None,
        )
        for i in items
    ]


# ── Endpoints ──────────────────────────────────────────────────────────────


@router.get("", response_model=list[FaqItemRead])
def list_faq(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Les entrées actives, triées par catégorie puis ordre — celles que le lecteur lit.

    🔒 Le tri de pertinence se fait ICI (#2506) : un locataire ne reçoit pas les
    catégories des copropriétaires (`categorie_lue_par`). Le conseil et l'admin
    reçoivent tout, comme l'écran le leur montrait.
    """
    items = session.exec(
        select(FaqItem)
        .where(FaqItem.actif == True)  # noqa: E712
        .order_by(FaqItem.categorie, FaqItem.ordre, FaqItem.id)
    ).all()
    if not est_moderateur(user):
        items = [i for i in items if categorie_lue_par(i.categorie, user.statut)]
    return _lues(session, list(items), source=False)


@router.get("/gestes", response_model=GestesFaq)
def gestes_faq(user: Utilisateur = Depends(get_current_user)):
    """Le droit de rédiger la FAQ, servi au lecteur (#2654) : le site et l'app iOS le
    LISENT, aucun ne le recompose depuis les rôles (`standards/09` §8, règle 1).

    🔒 `est_moderateur` est le prédicat que `require_cs_or_admin` refuse — appelé,
    jamais recopié ; `test_gestes_faq_sondages_servis.py` joue les routes de
    rédaction pour chaque rôle et les confronte au champ servi.
    """
    return GestesFaq(peut_rediger=est_moderateur(user))


@router.get("/categories", response_model=list[str])
def list_categories(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Retourne la liste des catégories distinctes existantes."""
    rows = session.exec(
        select(distinct(FaqItem.categorie))
        .where(FaqItem.categorie != None, FaqItem.categorie != "")  # noqa: E711
        .order_by(FaqItem.categorie)
    ).all()
    return [r for r in rows if r]


@router.patch("/categories/rename", status_code=200, response_model=FaqRenommage)
def rename_category(
    body: FaqCategoryRename,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Renomme une catégorie sur toutes les entrées FAQ correspondantes."""
    if not body.new_name.strip():
        raise HTTPException(400, "Le nouveau nom de catégorie ne peut pas être vide")
    items = session.exec(select(FaqItem).where(FaqItem.categorie == body.old_name)).all()
    present_ou_404(items or None, "Catégorie introuvable")
    for item in items:
        item.categorie = body.new_name.strip()
        item.mis_a_jour_le = horloge.maintenant()
        session.add(item)
    session.commit()
    return {"count": len(items), "new_name": body.new_name.strip()}


@router.get("/all", response_model=list[FaqItemRead])
def list_faq_all(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Retourne toutes les entrées FAQ (actives + inactives), pour la gestion CS/Admin."""
    items = session.exec(
        select(FaqItem).order_by(FaqItem.categorie, FaqItem.ordre, FaqItem.id)
    ).all()
    return _lues(session, list(items), source=True)


@router.post("", response_model=FaqItemRead, status_code=201)
def create_faq(
    body: FaqItemCreate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    return _lues(session, [creer_entree(session, body)], source=True)[0]


@router.patch("/reorder", status_code=204)
def reorder_faq(
    body: list[FaqReorderItem],
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Met à jour l'ordre d'affichage de plusieurs entrées FAQ en une seule requête."""
    for entry in body:
        item = session.get(FaqItem, entry.id)
        if item:
            item.ordre = entry.ordre
            session.add(item)
    session.commit()


@router.patch("/{item_id}", response_model=FaqItemRead)
def update_faq(
    item_id: int,
    body: FaqItemUpdate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    item = ou_404(session, FaqItem, item_id, "Entrée FAQ")
    data = body.model_dump(exclude_unset=True)
    #  Les apps publiées renvoient la réponse telle qu'elles la lisent, prix écrits : inchangée,
    #  elle garde ses repères.
    if data.get("reponse") == _lues(session, [item], source=False)[0].reponse:
        del data["reponse"]
    for k, v in data.items():
        setattr(item, k, v)
    item.mis_a_jour_le = horloge.maintenant()
    session.add(item)
    session.commit()
    session.refresh(item)
    return _lues(session, [item], source=True)[0]


@router.delete("/{item_id}", status_code=204)
def delete_faq(
    item_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    item = ou_404(session, FaqItem, item_id, "Entrée FAQ")
    session.delete(item)
    session.commit()

"""Admin › Copropriété › Lots — constats, re-dérivation, périmètres posés à la main (#2216).

Inclus par `routers/lots.py`, même préfixe `/lots/admin/…`, même dépendance que
l'atelier d'import (`require_cs_or_admin`). La liste des lots elle-même est
`GET /lots/admin/tous`, qui rend déjà leur désignation : ce routeur n'en rend pas
une seconde.

La porte ou la place d'un lot se corrige ici (#3860), son étage aussi (#4217), son nom
courant s'y saisit (#3959) ; le reste de sa désignation vient de l'acte.

🔴 Pas de création de lot ici : un lot naît d'un acte, il entre par l'import.
Ni de clé de charges : elle naît de l'état descriptif. Le conseil n'en règle que ce
que l'acte ne dit pas — appelée ou non par le syndic, son libellé sur l'appel de
fonds (#2252).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.charges import CleDeCharges
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.perimetre import LotPerimetre, Perimetre, RelationLotPerimetre
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.constats import Constat
from app.utils.constats_lots import constater, relever
from app.utils.etages import etage_admis, etage_label
from app.utils.langue import langue_de_la_requete
from app.utils.libelles_lot import nom_du_lot
from app.utils.perimetres.lots import rederiver
from app.utils.recuperer import ou_404, present_ou_404

router = APIRouter()


class Rederivation(BaseModel):
    modifies: int


class PerimetreManuel(CorpsRecu):
    perimetre_id: int
    relation: Literal["situe_dans", "desservi_par"]


class CleRead(BaseModel):
    id: int
    code: str
    libelle: str
    denominateur: int
    description: str | None = None
    appelee: bool
    libelle_syndic: str | None = None

    class Config:
        from_attributes = True


class CleUpdate(CorpsRecu):
    appelee: bool | None = None
    #: Vide → aucun libellé : le rapprochement se tait plutôt que d'afficher un blanc.
    libelle_syndic: TexteCourt | None = None


@router.get("/admin/constats", response_model=list[Constat])
def constats_des_lots(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    #  Dans la langue du lecteur (#3495).
    langue = langue_de_la_requete(request)
    return constater(relever(session, langue), langue)


@router.post("/admin/rederiver", response_model=Rederivation)
def rederiver_les_lots(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Recalcule les périmètres DÉRIVÉS de tous les lots ; les lignes manuelles restent."""
    modifies = rederiver(session, session.exec(select(Lot)).all())
    session.commit()
    return Rederivation(modifies=modifies)


@router.post("/admin/{lot_id}/perimetres", status_code=201)
def poser_un_perimetre(
    lot_id: int,
    body: PerimetreManuel,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Un périmètre posé à la main (`derive = faux`) : une re-dérivation le garde."""
    ou_404(session, Lot, lot_id, "Lot")
    ou_404(session, Perimetre, body.perimetre_id, "Périmètre")
    relation = RelationLotPerimetre(body.relation)
    existante = session.exec(
        select(LotPerimetre).where(
            LotPerimetre.lot_id == lot_id,
            LotPerimetre.perimetre_id == body.perimetre_id,
            LotPerimetre.relation == relation,
        )
    ).first()
    if existante is None:
        session.add(
            LotPerimetre(
                lot_id=lot_id, perimetre_id=body.perimetre_id, relation=relation, derive=False
            )
        )
    else:
        existante.derive = False
        session.add(existante)
    session.commit()
    from app.utils import mes_batiments

    mes_batiments.invalider_cache()
    return {"ok": True}


@router.delete("/admin/{lot_id}/perimetres/{perimetre_id}/{relation}", status_code=204)
def retirer_un_perimetre(
    lot_id: int,
    perimetre_id: int,
    relation: Literal["situe_dans", "desservi_par"],
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Retire une ligne posée À LA MAIN — une ligne dérivée revient à la re-dérivation."""
    ligne = session.exec(
        select(LotPerimetre).where(
            LotPerimetre.lot_id == lot_id,
            LotPerimetre.perimetre_id == perimetre_id,
            LotPerimetre.relation == RelationLotPerimetre(relation),
        )
    ).first()
    ligne = present_ou_404(ligne, "Ce périmètre n'est pas posé sur ce lot")
    if ligne.derive:
        raise HTTPException(409, "Un périmètre dérivé se recalcule : il ne se retire pas à la main")
    session.delete(ligne)
    session.commit()
    from app.utils import mes_batiments

    mes_batiments.invalider_cache()


class PorteOuPlace(CorpsRecu):
    #: « 66 », « 5 & 6 » ; vide → aucune porte ni place connue.
    numero_usage: str | None = Field(default=None, max_length=20)


class PorteEnregistree(PorteOuPlace):
    #: Le nom recomposé (`libelles_lot.nom_du_lot`) : l'écran le montre sans le refaire (#4022).
    nom_du_lot: str


@router.patch("/admin/{lot_id}/porte", response_model=PorteEnregistree)
def corriger_la_porte(
    lot_id: int,
    body: PorteOuPlace,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """La porte ou la place d'un lot, corrigée à la main (#3860) — et rien d'autre.

    Elle n'était écrite que par l'import de l'état descriptif : une place mal saisie
    (« 86 » pour « 66 ») obligeait à tout réimporter. ⚠️ Un import suivant la réécrit
    depuis son fichier (`etat_descriptif_application`) : l'écran le dit, et le fichier
    se corrige aussi.
    """
    lot = ou_404(session, Lot, lot_id, "Lot")
    lot.numero_usage = (body.numero_usage or "").strip() or None
    session.add(lot)
    session.commit()
    return PorteEnregistree(
        numero_usage=lot.numero_usage, nom_du_lot=nom_du_lot(lot, langue_de_la_requete(request))
    )


class EtageCorrige(CorpsRecu):
    #: 0 = rez-de-chaussée, négatif = sous-sol ; `null` → étage inconnu. Sans valeur par
    #: défaut : un corps vide se refuse (422) plutôt que d'effacer.
    etage: int | None


class EtageEnregistre(BaseModel):
    etage: int | None = None
    #: En clair (`etages.etage_label`), comme la liste des lots les sert (#2633).
    etage_libelle: str
    etage_libelle_complet: str


@router.patch("/admin/{lot_id}/etage", response_model=EtageEnregistre)
def corriger_l_etage(
    lot_id: int,
    body: EtageCorrige,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """L'étage d'un lot, corrigé à la main (#4217) — et rien d'autre.

    Le pendant, pour tout lot, de `PATCH /lots/{lot_id}/etage`, que son occupant prend
    depuis le profil : mêmes bornes, `utils/etages.etage_admis`. ⚠️ Un import de l'état
    descriptif le réécrit quand son fichier donne un niveau (`etat_descriptif_application`),
    et le garde sinon : l'écran le dit.
    """
    lot = ou_404(session, Lot, lot_id, "Lot")
    lot.etage = etage_admis(body.etage)
    session.add(lot)
    session.commit()
    langue = langue_de_la_requete(request)
    return EtageEnregistre(
        etage=lot.etage,
        etage_libelle=etage_label(lot.etage, langue=langue),
        etage_libelle_complet=etage_label(lot.etage, suffixe=True, langue=langue),
    )


class NomCourant(CorpsRecu):
    #: « Local à vélos » ; vide → le lot reprend sa nature et son numéro.
    nom_courant: str | None = Field(default=None, max_length=60)


class LotNomme(NomCourant):
    #: Le nom recomposé (`libelles_lot.nom_du_lot`) : l'écran le montre sans le refaire.
    nom_du_lot: str


@router.patch("/admin/{lot_id}/nom-courant", response_model=LotNomme)
def nommer_le_lot(
    lot_id: int,
    body: NomCourant,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le nom que les résidents emploient (#3959) — et rien d'autre : la désignation du
    règlement vient de l'acte, un import suivant garde ce nom."""
    lot = ou_404(session, Lot, lot_id, "Lot")
    lot.nom_courant = (body.nom_courant or "").strip() or None
    session.add(lot)
    session.commit()
    return LotNomme(
        nom_courant=lot.nom_courant, nom_du_lot=nom_du_lot(lot, langue_de_la_requete(request))
    )


@router.get("/admin/cles", response_model=list[CleRead])
def cles_de_charges(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Les clés du règlement, dans l'ordre de l'état descriptif (#2252)."""
    cles = session.exec(select(CleDeCharges).order_by(CleDeCharges.ordre, CleDeCharges.id))
    return [CleRead.model_validate(c) for c in cles.all()]


@router.patch("/admin/cles/{cle_id}", response_model=CleRead)
def regler_une_cle(
    cle_id: int,
    body: CleUpdate,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Appelée ou non par le syndic, et son libellé sur l'appel de fonds — rien d'autre :
    libellé, dénominateur et parts restent ceux de l'acte (#2252)."""
    cle = ou_404(session, CleDeCharges, cle_id, "Clé de charges")
    champs = body.model_dump(exclude_unset=True)
    if champs.get("appelee") is not None:
        cle.appelee = champs["appelee"]
    if "libelle_syndic" in champs:
        cle.libelle_syndic = (champs["libelle_syndic"] or "").strip() or None
    session.add(cle)
    session.commit()
    session.refresh(cle)
    return CleRead.model_validate(cle)

"""Router lots — l'import (staging) des lots, réservé au conseil et à l'admin.

Extrait de `lots.py` le 09/09/2026, sur refus du contrôle de modularité : ce
fichier a franchi les 500 lignes en recevant l'écriture de l'étage d'un lot
(#835), et la règle est « au fil de l'eau ».

La coupe suit la nature des endpoints, pas l'arithmétique. `lots.py` répond à
« quels sont MES lots, et que puis-je en dire » — consultation, commandes
d'accès, l'étage de son propre logement. Ce module-ci est un **atelier
d'administration** : téléverser un tableur, rapprocher ses lignes de comptes
existants, arbitrer les cas douteux. Deux publics, deux rythmes de changement.

⚠️ Les routes ne bougent PAS : ce module expose son propre `APIRouter`, que
`lots.py` inclut à la fin du sien. `main.py` ne change pas, et les chemins
`/lots/admin/imports/…` restent identiques — un déplacement de fichier ne doit
rien changer à ce que le front appelle.

⚠️ L'inclusion est faite **après** `/{lot_id}`, comme la déclaration l'était :
FastAPI résout dans l'ordre de déclaration, et l'ordre relatif est ici sans
conséquence (ces chemins ont trois segments ou plus, `/{lot_id}` un seul) — mais
le préserver évite d'avoir à le redémontrer au prochain ajout.
"""

from __future__ import annotations

import json
from app.utils import apres_rattachement, horloge
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.utils.batiments import libelle_batiment
from app.utils.libelles_lot import libelle_type_lot
from app.utils.langue import langue_de_la_requete
from app.utils.noms import cle_de_classement, nom_affiche
from app.auth.deps import require_cs_or_admin
from app.contrat import REPONSE_FICHIER
from app.database import get_session
from app.models.core import (
    Batiment,
    Lot,
    LotImport,
    StatutLotImport,
    UserLot,
    Utilisateur,
)
from app.schemas_communs import CorpsRecu
from app.utils.coproprietaires_exportes import SEPARATEUR_NOMS, noms_de_fichier
from app.utils.correction_import_lot import (
    comptes_nommes,
    encore_au_lot,
    lier_les_occupants,
    suivre_la_correction,
)
from app.utils.export_imports import xlsx_des_lots
from app.utils.export_xlsx import nom_d_export, reponse_classeur
from app.utils.resolution_lots import (
    lot_de_import_ou_409,
    rapprocher_imports,
    resoudre_imports,
)
from app.utils.recuperer import ou_404, ou_rien
from app.utils.valeurs import valeur
from app.utils.fichiers import lire_tableur_recu
from app.utils.lots_rattaches import (
    occupants_de,
    titre_sur_la_ligne,
)
from app.utils.vente_depuis_fichier import comptes_coproprietaires, lecteur_des_perimees

router = APIRouter()


#  Import staging  endpoints


@router.post("/admin/imports/upload", status_code=201)
def upload_import_lots(
    file: UploadFile = File(...),
    remplacer: bool = Query(False),
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Upload un Excel, auto-matche et résout automatiquement les copropriétaires."""
    from app.utils.import_lots import importer_depuis_bytes

    contenu = lire_tableur_recu(file)
    stats_import = importer_depuis_bytes(contenu, session=session, remplacer=remplacer)
    #  Rapprocher PUIS résoudre — deux étapes, une écriture chacune (#829).
    #  Ce bloc était recopié dans `auto_match_imports` juste en dessous, et les
    #  deux copies avaient déjà dérivé sur l'affectation du statut.
    rapprocher_imports(session)
    session.flush()
    # Auto-résolution copropriétaires
    stats_resolve = resoudre_imports(session)
    session.commit()
    #  L'écran lit `erreurs` : une ligne que la résolution refuse s'y dit aussi (#4086).
    return {
        **stats_import,
        **{"auto_" + k: v for k, v in stats_resolve.items()},
        "erreurs": stats_import["erreurs"] + stats_resolve["erreurs"],
    }


def _liens_actifs(session: Session) -> set[tuple[int, int]]:
    lignes = session.exec(select(UserLot.user_id, UserLot.lot_id).where(UserLot.actif == True))  # noqa: E712
    return set(lignes.all())


def _lecteurs(session: Session) -> tuple:
    """Ce que chaque ligne lit autour d'elle, lu une fois pour la liste."""
    return comptes_coproprietaires(session), lecteur_des_perimees(session), _liens_actifs(session)


def _imp_row(imp: LotImport, session: Session, langue: str, lecteurs: tuple) -> dict:
    """`lecteurs` : ceux de `_lecteurs`."""
    comptes, perimee, liens = lecteurs
    #  Vendu depuis ce fichier : l'écran nomme les copropriétaires d'aujourd'hui (#4128).
    actuels = comptes.get(imp.lot_id, [])
    vendu = perimee(imp)
    lot = session.get(Lot, imp.lot_id) if imp.lot_id else None
    bat = session.get(Batiment, imp.batiment_id) if imp.batiment_id else None

    # Libellé bâtiment
    if bat:
        bat_nom = libelle_batiment(bat, langue)
    elif imp.batiment_id:
        bat_nom = str(imp.batiment_id)
    else:
        bat_nom = "P"  # parking sans bâtiment

    # Résoudre chaque utilisateur depuis DB
    utilisateurs_out = []
    for entry in occupants_de(imp):
        uid = entry.get("user_id")
        tl = entry.get("type_lien", "propriétaire")
        u = session.get(Utilisateur, uid) if uid else None
        utilisateurs_out.append(
            {
                "user_id": uid,
                "type_lien": tl,
                #  Cité par la ligne résolue sans lien actif : l'écran le dit.
                "rattache": imp.statut != StatutLotImport.resolu or (uid, imp.lot_id) in liens,
                "utilisateur": (
                    {
                        "id": u.id,
                        "prenom": u.prenom,
                        "nom": u.nom,
                        "nom_affiche": nom_affiche(u.prenom, u.nom),
                    }
                    if u
                    else None
                ),
            }
        )

    return {
        "id": imp.id,
        "batiment_id": imp.batiment_id,
        "batiment_nom": bat_nom,
        "numero": imp.numero,
        "type_raw": imp.type_raw,
        "etage_raw": imp.etage_raw,
        "no_coproprietaire": None if vendu else imp.no_coproprietaire,
        "nom_coproprietaire": (
            SEPARATEUR_NOMS.join(noms_de_fichier(actuels)) if vendu else imp.nom_coproprietaire
        ),
        "fichier_anterieur": vendu,
        "statut": valeur(imp.statut),
        "lot_id": imp.lot_id,
        "lot_label": (
            f"{libelle_batiment(lot.batiment, langue)} — {lot.numero} "
            f"({libelle_type_lot(lot.type, langue)})"
            if lot and lot.batiment
            else (f"#{imp.lot_id}" if imp.lot_id else None)
        ),
        "utilisateurs": utilisateurs_out,
        "notes_admin": imp.notes_admin,
        "importe_le": imp.importe_le.isoformat() if imp.importe_le else None,
        "resolu_le": imp.resolu_le.isoformat() if imp.resolu_le else None,
    }


@router.get("/admin/imports")
def list_imports(
    statut: Optional[str] = Query(None),
    tri: Optional[str] = Query("copro", description="copro | batiment | numero"),
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    stmt = select(LotImport)
    if statut:
        stmt = stmt.where(LotImport.statut == statut)
    if tri == "batiment":
        stmt = stmt.order_by(LotImport.batiment_id, LotImport.numero)
    elif tri == "numero":
        stmt = stmt.order_by(LotImport.numero)
    else:  # copro (défaut) — le NOM se classe plus bas : celui que l'écran montre
        stmt = stmt.order_by(
            LotImport.no_coproprietaire,
            LotImport.batiment_id,
            LotImport.numero,
        )
    imports = session.exec(stmt).all()
    langue = langue_de_la_requete(request)
    lecteurs = _lecteurs(session)
    lignes = [_imp_row(imp, session, langue, lecteurs) for imp in imports]
    if tri not in ("batiment", "numero"):
        lignes.sort(key=lambda ligne: cle_de_classement(None, ligne["nom_coproprietaire"]))
    return lignes


@router.get(
    "/admin/imports/export.xlsx", response_class=StreamingResponse, responses=REPONSE_FICHIER
)
def exporter_les_lots(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Les lots et leurs copropriétaires d'aujourd'hui, au format de l'import (#4030)."""
    return reponse_classeur(xlsx_des_lots(session), nom_d_export("lots"))


@router.get("/admin/imports/stats")
def stats_imports(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    all_imps = session.exec(select(LotImport)).all()
    return {
        "total": len(all_imps),
        "en_attente": sum(1 for x in all_imps if x.statut == StatutLotImport.en_attente),
        "utilisateur_lie": sum(1 for x in all_imps if x.statut == StatutLotImport.utilisateur_lie),
        "lot_lie": sum(1 for x in all_imps if x.statut == StatutLotImport.lot_lie),
        "resolu": sum(1 for x in all_imps if x.statut == StatutLotImport.resolu),
        "ignore": sum(1 for x in all_imps if x.statut == StatutLotImport.ignore),
        "avec_user": sum(1 for x in all_imps if occupants_de(x)),
    }


class UserLienItem(CorpsRecu):
    user_id: int
    type_lien: str = "propriétaire"  # propriétaire | locataire
    #  Ajouté dans ce formulaire, fût-il déjà sur la ligne : retiré puis remis, il se rattache.
    #  Sans réponse, un compte que la ligne ne nommait pas est un ajout.
    rattacher: Optional[bool] = None


class PatchImport(CorpsRecu):
    lot_id: Optional[int] = None
    utilisateurs: Optional[list[UserLienItem]] = None  # remplace l'ancien user_id unique
    notes_admin: Optional[str] = None


@router.patch("/admin/imports/{imp_id}")
def patch_import(
    imp_id: int,
    body: PatchImport,
    session: Session = Depends(get_session),
    cs: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    imp = ou_404(session, LotImport, imp_id, "Import")
    lot_avant, avant = imp.lot_id, occupants_de(imp)
    #  `null` délie le lot et vide la note ; un champ ABSENT, lui, ne change rien.
    if "lot_id" in body.model_fields_set:
        imp.lot_id = body.lot_id or None
    if "notes_admin" in body.model_fields_set:
        imp.notes_admin = body.notes_admin or None
    if body.utilisateurs is not None:
        imp.utilisateurs_json = json.dumps(
            [{"user_id": u.user_id, "type_lien": u.type_lien} for u in body.utilisateurs],
            ensure_ascii=False,
        )
    if imp.statut == StatutLotImport.resolu:
        nommes = comptes_nommes(avant)
        choisis = {
            titre_sur_la_ligne(u.model_dump())
            for u in body.utilisateurs or []
            if (u.user_id not in nommes if u.rattacher is None else u.rattacher)
        }
        suivre_la_correction(session, imp, lot_avant, avant, choisis, cs.id)
    elif imp.statut != StatutLotImport.ignore:
        imp.statut = StatutLotImport.lot_lie if imp.lot_id else StatutLotImport.en_attente
    session.add(imp)
    session.commit()
    session.refresh(imp)
    return _imp_row(imp, session, langue_de_la_requete(request), _lecteurs(session))


@router.post("/admin/imports/{imp_id}/resoudre", status_code=200)
def resoudre_import(
    imp_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    imp = ou_404(session, LotImport, imp_id, "Import")
    if imp.statut == StatutLotImport.resolu:
        raise HTTPException(400, "Déjà résolu")

    # 1. Trouver ou créer le Lot
    lot = lot_de_import_ou_409(session, imp)
    imp.lot_id = lot.id

    # 2. Créer les UserLot pour chaque utilisateur lié
    occupants = occupants_de(imp)
    restes = encore_au_lot(session, occupants, lot.id)
    lier_les_occupants(session, restes, lot.id)
    #  Retirés de la ligne : s'ils reviennent, les y ajouter les rattache. L'écran le dit.
    partis = [ou_rien(session, Utilisateur, o["user_id"]) for o in occupants if o not in restes]
    imp.utilisateurs_json = json.dumps(restes, ensure_ascii=False)
    apres_rattachement.suivre(session)

    imp.statut = StatutLotImport.resolu
    imp.resolu_le = horloge.maintenant()
    session.add(imp)
    session.commit()
    return {
        "ok": True,
        "lot_id": lot.id,
        "nb_liens": len(restes),
        "deja_partis": [nom_affiche(u.prenom, u.nom) for u in partis if u],
    }


@router.post("/admin/imports/{imp_id}/ignorer", status_code=200)
def ignorer_import(
    imp_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    imp = ou_404(session, LotImport, imp_id, "Import")
    imp.statut = StatutLotImport.ignore
    session.add(imp)
    session.commit()
    return {"ok": True}


#  🔴 `_auto_resoudre_proprietaires_batch` vit dans `utils/resolution_lots`
#  depuis #829. Cette copie-ci sautait tout import dont un occupant était
#  locataire, et posait les `UserLot` SANS revalider le nom — l'autre voie
#  faisait l'inverse des deux. Le résultat dépendait du bouton employé.


@router.post("/admin/imports/auto-resoudre", status_code=200)
def auto_resoudre_imports(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Résout automatiquement tous les imports copropriétaires matchés (lot + user liés)."""
    stats = resoudre_imports(session)
    #  Le module ne committe pas : c'est l'appelant qui décide de la portée
    #  de sa transaction, et ici l'endpoint se termine.
    session.commit()
    return stats


@router.post("/admin/imports/auto-match", status_code=200)
def auto_match_imports(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Tente de lier automatiquement les LotImport aux Lot et Utilisateur existants.
    Utilise l'algorithme robuste de matching (accents, tirets, noms composés, bigrammes)."""
    matches = rapprocher_imports(session)
    session.commit()
    return {"matches": matches}

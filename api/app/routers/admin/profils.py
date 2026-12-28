"""Admin — Workflow de validation des demandes de modification de profil.

Extrait de `admin.py` (2057 lignes) le 06/08/2026, sans modification de logique.
Voir `__init__.py` pour la règle de découpage.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session, select
from app.utils.batiments import libelle_batiment_ou
from app.auth.deps import est_moderateur, require_cs_or_admin
from app.database import get_session
from app.models.core import (
    Batiment,
    DemandeModificationProfil,
    RoleUtilisateur,
    StatutDemandeProfil,
    StatutUtilisateur,
    Utilisateur,
)
from app.schemas_communs import CorpsRecu
from app.utils import horloge
from app.utils.noms import nom_affiche
from app.utils.recuperer import ou_404
from app.utils.cloche import sonner_systeme
from app.utils.comptes import comptes_ouverts
from app.utils.roles_du_statut import changer_statut
from app.utils.annonce_compte import Annonce
from app.utils.demandes_profil import DemandeModifRead, lire_demande
from app.utils.langue import langue_de_la_requete
from app.utils.valeurs import valeur

router = APIRouter()


class DemandeProfilEnAttente(DemandeModifRead):
    """Une demande de la file du conseil : la demande, plus ce qui identifie le demandeur.

    Typée depuis #2618 : la route rendait des `dict` que le contrat annonçait `{}`,
    et l'app iOS les relisait « en miroir ».
    """

    utilisateur_nom: str
    utilisateur_email: str | None = None
    statut_actuel: str | None = None
    batiment_actuel: str | None = None


class DemandeProfilTraitee(BaseModel):
    """`POST /admin/demandes-profil/{id}/traiter` : le nouvel état, et la phrase à afficher.

    `annonce` est composée ICI et lue par le site ET l'app iOS (#2618), comme celle
    d'un compte traité (`CompteTraiteResult`, #2522).
    """

    statut: str
    annonce: Annonce


# ── Demandes de modification de profil ─────────────────────────────────


@router.get("/demandes-profil", response_model=list[DemandeProfilEnAttente])
def list_demandes_profil(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Liste toutes les demandes de modification de profil en attente."""
    langue = langue_de_la_requete(request)
    demandes = session.exec(
        select(DemandeModificationProfil)
        .where(DemandeModificationProfil.statut_demande == StatutDemandeProfil.en_attente)
        .order_by(DemandeModificationProfil.cree_le)
    ).all()
    result = []
    for d in demandes:
        utilisateur = session.get(Utilisateur, d.utilisateur_id)
        item = lire_demande(session, d, langue=langue).model_dump()
        item["utilisateur_nom"] = (
            nom_affiche(utilisateur.prenom, utilisateur.nom) if utilisateur else "?"
        )
        item["utilisateur_email"] = utilisateur.email if utilisateur else None
        item["statut_actuel"] = valeur(utilisateur.statut) if utilisateur else None
        item["batiment_actuel"] = libelle_batiment_ou(
            session.get(Batiment, utilisateur.batiment_id)
            if utilisateur and utilisateur.batiment_id
            else None,
            None,
            langue=langue,
        )
        result.append(item)
    return result


class DemandeProfilAction(CorpsRecu):
    action: str  # approuver | rejeter
    motif_refus: str | None = None


def _exiger_un_autre_regard(session: Session, demandeur: Utilisateur, membre: Utilisateur) -> None:
    """Un membre du conseil n'approuve pas sa propre demande quand un autre peut le faire.

    Seul à modérer, il l'approuve : personne d'autre ne le pourrait. L'administrateur aussi, qui
    corrige déjà sa fiche. Retirer sa demande en la rejetant reste permis à tous.
    """
    if demandeur.id != membre.id or membre.has_role(RoleUtilisateur.admin):
        return
    if any(est_moderateur(compte) for compte in comptes_ouverts(session, sauf=membre.id)):
        raise HTTPException(
            400, "Votre propre demande s'approuve par un autre membre du conseil syndical."
        )


@router.post("/demandes-profil/{demande_id}/traiter", response_model=DemandeProfilTraitee)
def traiter_demande_profil(
    demande_id: int,
    body: DemandeProfilAction,
    session: Session = Depends(get_session),
    cs: Utilisateur = Depends(require_cs_or_admin),
):
    demande = ou_404(session, DemandeModificationProfil, demande_id, "Demande")
    if demande.statut_demande != StatutDemandeProfil.en_attente:
        raise HTTPException(400, "Cette demande a déjà été traitée.")

    utilisateur = ou_404(session, Utilisateur, demande.utilisateur_id, "Utilisateur")

    if body.action == "approuver":
        _exiger_un_autre_regard(session, utilisateur, cs)
        if demande.statut_souhaite:
            #  🔴 Les rôles suivent le statut (#2161) : `require_proprietaire` lit
            #  les RÔLES. Statut, rôles et journal en un geste, le même que la
            #  fiche de l'administrateur.
            changer_statut(utilisateur, StatutUtilisateur(demande.statut_souhaite), acteur_id=cs.id)
        if demande.batiment_id_souhaite:
            utilisateur.batiment_id = demande.batiment_id_souhaite
        demande.statut_demande = StatutDemandeProfil.approuvee
        sonner_systeme(
            session,
            "compte",
            destinataire_id=utilisateur.id,
            type="system",
            titre="Modification de profil approuvée",
            corps="Votre demande de modification de profil a été approuvée.",
            lien="/profil",
        )
    elif body.action == "rejeter":
        demande.statut_demande = StatutDemandeProfil.rejetee
        demande.motif_refus = body.motif_refus
        sonner_systeme(
            session,
            "compte",
            destinataire_id=utilisateur.id,
            type="system",
            titre="Modification de profil refusée",
            corps=body.motif_refus or "Votre demande de modification de profil a été refusée.",
            lien="/profil",
        )
    else:
        raise HTTPException(400, "Action invalide (approuver | rejeter)")

    demande.traite_par_id = cs.id
    demande.traite_le = horloge.maintenant()
    session.add(demande)
    session.add(utilisateur)
    session.commit()
    approuvee = demande.statut_demande == StatutDemandeProfil.approuvee
    return DemandeProfilTraitee(
        statut=valeur(demande.statut_demande),
        annonce=Annonce(
            ton="success" if approuvee else "info",
            texte="Demande approuvée." if approuvee else "Demande rejetée.",
        ),
    )

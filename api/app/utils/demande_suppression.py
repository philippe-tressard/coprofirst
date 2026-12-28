"""Supprimer SON compte (#2699) — effacement immédiat depuis le 28/12/2026.

## Pourquoi

La revue de l'App Store (règle 5.1.1 v) exige qu'une app qui ouvre des comptes
permette d'en LANCER la suppression depuis l'app. Jusque-là, seul l'administrateur
supprimait un compte, et le droit à l'effacement passait par courriel (#772).

## Les règles arbitrées

1. **L'effacement est immédiat, sans intervention de l'administration** (28/12/2026 ;
   remplace la « demande traitée par l'administration » du 12/11/2026).
2. **Le mot de passe est exigé** : une session volée ne suffit pas. Un courriel
   dit au titulaire que son compte a été effacé.
3. **La même mécanique que l'administration** : `exiger_fermeture_permise` (un rôle
   qui ne doit pas rester vacant refuse le geste), puis
   `suppression_compte.supprimer_compte`, celle de `DELETE /admin/utilisateurs/{id}`.
   Ce qu'elle efface et ce qu'elle garde sans nom est dit à la personne AVANT
   (`CONSEQUENCES`), servi par l'API : le site et les apps lisent le même texte,
   dans la langue de l'interface (section `suppression` du catalogue, #4203).
4. **La démonstration accepte le geste et n'efface jamais** (`demo.est_demo`) :
   ses comptes sont partagés et publiés — la revue d'Apple y voit le geste aboutir.
5. **La file de l'administration** ne sert plus qu'aux demandes déposées avant le
   28/12/2026 et restées ouvertes ; leur auteur peut les retirer.

Journal de sécurité : demande créée, retirée, traitée — un identifiant, jamais une
adresse. Après l'effacement, la ligne du journal est la seule trace qui reste.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from fastapi import BackgroundTasks, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth.identites_externes import liens_du_compte
from app.auth.preuve_identite import exiger_preuve
from app.models.core import Utilisateur
from app.models.validations import DemandeSuppressionCompte, StatutDemandeSuppression
from app.utils import demo, horloge
from app.utils.annonce_compte import Annonce
from app.utils.cloche import sonner_systeme
from app.utils.delais_rgpd import DELAI_TRAITEMENT_DEMANDE_JOURS
from app.utils.destinataires import site_manager_user_id
from app.utils.gestes_roles import exiger_fermeture_permise
from app.utils.journal_securite import journaliser_securite
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.lecture import lire_objet
from app.utils.messages_api import traduire
from app.utils.noms import nom_affiche
from app.utils.recuperer import ou_404, present_ou_404
from app.utils.suppression_compte import supprimer_compte
from app.utils.textes_legaux.publication import avis_de_traduction

#: Le délai maximal annoncé pour traiter une demande. La politique de
#: confidentialité le compose de la même constante (`utils/delais_rgpd`,
#: `seed/contenus_legaux_suppression`) : il ne peut pas diverger.
DELAI_TRAITEMENT_JOURS = DELAI_TRAITEMENT_DEMANDE_JOURS

#: Ce que la personne lit AVANT de confirmer — le site et les apps le lisent ici.
#: Il dit ce que fait `supprimer_compte`, et rien d'autre : ce qui part est
#: `suppression_compte.CONTENUS_PERSONNELS`, ce qui reste sans nom
#: `CONTENUS_GARDES` (#1688, #1821). 🔒 `test_consequences_suppression.py` rapproche
#: chaque entrée des deux tables d'un mot de ce texte, ou déclare son omission (#3134).
CONSEQUENCES: tuple[str, ...] = (
    #  En PREMIER : dans les apps installées, c'est la seule annonce de l'immédiat.
    "La suppression est prise en compte immédiatement, sans retour arrière.",
    "Votre compte et vos données personnelles sont effacés : profil, liens à vos lots, "
    "demandes de badge et de modification, notifications, sessions et appareils, "
    "petites annonces, avis, délégations et mandats, baux de vos lots, signalements et "
    "masques, réponses sur votre arrivée ou votre achat, suivi de votre départ, "
    "historique de navigation.",
    "Les badges d'accès restent attachés à leur lot : seul le lien à votre nom est retiré.",
    "Ce que vous avez écrit ou publié dans la vie collective de la résidence — dossiers "
    "et leurs messages, consultations et votes, idées et soutiens, réponses dans les échanges, documents "
    "et rapports, règles de la résidence, annonces du hall, questions au règlement, "
    "évaluations des prestataires — reste, sans votre nom : il est attribué à "
    "« Ancien résident ».",
    #  Ce que « sans votre nom » ne couvre pas : la politique le dit, ce texte le taisait (#4203).
    "Ce que chacun a écrit n'est pas modifié : votre nom peut y rester, la politique de "
    "confidentialité donne des exemples.",
    "L'historique des baux et des lots loués, commentaires compris, reste lui aussi, sans "
    "votre nom d'auteur, pendant la durée que donne la politique de confidentialité.",
)

#: Ce qui reste CHEZ le fournisseur d'un compte lié (#3775) : le serveur ne garde aucun jeton,
#: il ne peut donc pas y révoquer l'autorisation. Apple demande alors de diriger la personne
#: vers le retrait manuel (TN3194, lu le 25/12/2026) ; le chemin est celui de leur aide.
RETRAIT_CHEZ_LE_FOURNISSEUR: dict[str, str] = {
    "google": "Votre lien à Google est effacé ici, pas chez Google. Pour y retirer ce site : "
    "dans votre compte Google, page « Applications associées ».",
    "apple": "Votre lien à Apple est effacé ici, pas chez Apple. Pour y retirer ce site : "
    "sur iPhone, Réglages › votre nom › Se connecter avec Apple ; sinon, sur account.apple.com.",
}


class RaisonSuppression(str, Enum):
    vente = "vente"
    depart_locataire = "depart_locataire"
    autre = "autre"


#: Proposées à qui supprime son compte, facultatives : un droit d'effacement ne se motive pas.
RAISONS: dict[RaisonSuppression, str] = {
    RaisonSuppression.vente: "Vente",
    RaisonSuppression.depart_locataire: "Départ du locataire",
    RaisonSuppression.autre: "Autre",
}


class ChoixRaison(BaseModel):
    code: RaisonSuppression
    libelle: str


DEJA_OUVERTE = "Une demande de suppression est déjà en cours."
PAS_OUVERTE = "Cette demande n'est plus en cours."


class DemandeSuppressionRead(BaseModel):
    """Une demande de suppression, telle que la personne et l'administration la lisent."""

    id: int
    statut: StatutDemandeSuppression
    cree_le: datetime
    traitee_le: Optional[datetime] = None
    #: Servi, jamais recopié par un client : le délai maximal annoncé.
    delai_annonce_jours: int = DELAI_TRAITEMENT_JOURS
    #: Vrai quand le compte vient d'être effacé : le client ferme la session.
    compte_efface: bool = False

    class Config:
        from_attributes = True


class EtatDemandeSuppression(BaseModel):
    """`GET /auth/demande-suppression` : ma demande en cours (ou rien), et ce qu'il faut savoir avant."""

    demande: Optional[DemandeSuppressionRead] = None
    #: Absent sans demande d'avant : les apps installées en composaient « traitée sous N jours ».
    delai_annonce_jours: Optional[int] = None
    consequences: list[str]
    #: Les raisons proposées, dans la langue de l'interface.
    raisons: list[ChoixRaison] = []


class DemandeSuppressionEnAttente(DemandeSuppressionRead):
    """Une demande de la file de l'administration : la demande, et qui la fait."""

    utilisateur_id: int
    utilisateur_nom: str
    utilisateur_email: Optional[str] = None
    motif: Optional[str] = None


class DemandeSuppressionTraitee(BaseModel):
    """`POST /admin/demandes-suppression/{id}/traiter` : le nouvel état, et la phrase à afficher."""

    statut: StatutDemandeSuppression
    compte_efface: bool
    annonce: Annonce


def lire(demande: DemandeSuppressionCompte) -> DemandeSuppressionRead:
    return lire_objet(DemandeSuppressionRead, demande)


def demande_ouverte(session: Session, user_id: int) -> Optional[DemandeSuppressionCompte]:
    """La demande en cours de ce compte, ou None — il n'y en a jamais deux."""
    return session.exec(
        select(DemandeSuppressionCompte).where(
            DemandeSuppressionCompte.utilisateur_id == user_id,
            DemandeSuppressionCompte.statut == StatutDemandeSuppression.ouverte.value,
        )
    ).first()


def dire_dans_la_langue(phrases: list[str], langue: str = LANGUE_PAR_DEFAUT) -> list[str]:
    """Ces phrases dans la langue, puis l'avis que le français fait foi. En français, telles quelles.

    🔴 Texte juridique : tout, ou rien. Une phrase sans traduction acceptée laisse la liste
    entière en français, jamais un mélange (🔒 `test_consequences_suppression_langue.py`).
    """
    avis = avis_de_traduction(langue)
    if avis is None:
        return phrases
    traduites = [traduire(p, langue, "suppression") for p in phrases]
    if any(code is None for _, code in traduites):
        return phrases
    return [*(texte for texte, _ in traduites), avis]


def etat(
    session: Session, user: Utilisateur, langue: str = LANGUE_PAR_DEFAUT
) -> EtatDemandeSuppression:
    ouverte = demande_ouverte(session, user.id)
    chez_eux = [RETRAIT_CHEZ_LE_FOURNISSEUR[x.fournisseur] for x in liens_du_compte(session, user)]
    return EtatDemandeSuppression(
        demande=lire(ouverte) if ouverte else None,
        delai_annonce_jours=DELAI_TRAITEMENT_JOURS if ouverte else None,
        consequences=dire_dans_la_langue([*CONSEQUENCES, *chez_eux], langue),
        raisons=[
            ChoixRaison(code=code, libelle=traduire(libelle, langue, "suppression")[0])
            for code, libelle in RAISONS.items()
        ],
    )


def deposer_demande(
    session: Session,
    user: Utilisateur,
    mot_de_passe: str,
    motif: Optional[str],
    background_tasks: BackgroundTasks,
    raison: Optional[RaisonSuppression] = None,
) -> DemandeSuppressionRead:
    """Efface le compte de `user` sur sa demande ; 400 si le mot de passe est faux, 409 si une
    demande d'avant est encore ouverte."""
    exiger_preuve(user, mot_de_passe, detail="demande de suppression")
    if demande_ouverte(session, user.id):
        raise HTTPException(409, DEJA_OUVERTE)

    demande = DemandeSuppressionCompte(utilisateur_id=user.id, motif=(motif or "").strip() or None)
    session.add(demande)
    session.flush()
    journaliser_securite("suppression_demandee", acteur_id=user.id, cible_id=user.id)
    return _effacer(session, demande, user, user, background_tasks, _dire_la_raison(raison, motif))


def _dire_la_raison(raison: Optional[RaisonSuppression], motif: Optional[str]) -> str:
    """Ce que le gestionnaire lit : la raison choisie et le commentaire, sans nom."""
    dits = [RAISONS[raison] if raison else None, (motif or "").strip() or None]
    return " — ".join(d for d in dits if d) or "non précisée"


def _prevenir_le_gestionnaire(session: Session, parti_id: int, raison: str) -> None:
    """Une information, aucun geste attendu : le compte n'existe plus, la raison reste."""
    gestionnaire = site_manager_user_id(session)
    if gestionnaire and gestionnaire != parti_id:
        sonner_systeme(
            session,
            "suppression_compte",
            destinataire_id=gestionnaire,
            type="system",
            titre="Un compte a été supprimé par son titulaire",
            corps=f"Raison donnée par la personne : {raison}",
            lien="/admin",
        )


def _effacer(
    session: Session,
    demande: DemandeSuppressionCompte,
    user: Utilisateur,
    acteur: Utilisateur,
    background_tasks: BackgroundTasks,
    raison: Optional[str] = None,
) -> DemandeSuppressionRead:
    """Traite la demande : efface le compte par la purge de l'administration — sauf en démo."""
    user_id, acteur_id = user.id, acteur.id
    demande.statut = StatutDemandeSuppression.traitee.value
    demande.traitee_le = horloge.maintenant()
    demande.traitee_par_id = acteur_id
    session.add(demande)
    #  Lue AVANT la purge : la ligne de la demande part avec le compte.
    traitee = lire(demande)

    if demo.est_demo():
        #  Règle 4 : la démonstration montre le geste, ses comptes restent.
        session.commit()
        journaliser_securite(
            "suppression_traitee", acteur_id=acteur_id, cible_id=user_id, detail="démonstration"
        )
        return traitee

    exiger_fermeture_permise(session, user)
    adresse, prenom = user.email, user.prenom
    supprimer_compte(session, user_id)
    #  Seulement quand la personne agit elle-même : l'administration sait ce qu'elle traite.
    if raison is not None:
        _prevenir_le_gestionnaire(session, user_id, raison)
    session.commit()
    journaliser_securite("suppression_traitee", acteur_id=acteur_id, cible_id=user_id)
    journaliser_securite("compte_supprime", acteur_id=acteur_id, cible_id=user_id)

    from app.utils.email import send_email as _send_email

    #  Le dernier courriel : le compte n'existe plus, seule l'adresse lue avant reste.
    #  Sans `destinataire_id` : aucune préférence ne le coupe.
    background_tasks.add_task(
        _send_email,
        code="suppression_compte_effectuee",
        to=adresse,
        context={"destinataire": {"prenom": prenom}},
    )
    traitee.compte_efface = True
    return traitee


def retirer(session: Session, user: Utilisateur) -> None:
    """La personne retire sa demande en cours ; 404 s'il n'y en a pas."""
    demande = present_ou_404(
        demande_ouverte(session, user.id), "Aucune demande de suppression en cours."
    )
    demande.statut = StatutDemandeSuppression.retiree.value
    demande.retiree_le = horloge.maintenant()
    session.add(demande)
    session.commit()
    journaliser_securite("suppression_retiree", acteur_id=user.id, cible_id=user.id)


def file_d_attente(session: Session) -> list[DemandeSuppressionEnAttente]:
    """Les demandes en cours, la plus ancienne d'abord — le délai court depuis elle."""
    demandes = session.exec(
        select(DemandeSuppressionCompte)
        .where(DemandeSuppressionCompte.statut == StatutDemandeSuppression.ouverte.value)
        .order_by(DemandeSuppressionCompte.cree_le)
    ).all()
    file = []
    for d in demandes:
        u = session.get(Utilisateur, d.utilisateur_id)
        file.append(
            lire_objet(
                DemandeSuppressionEnAttente,
                d,
                utilisateur_nom=nom_affiche(u.prenom, u.nom) if u else "?",
                utilisateur_email=u.email if u else None,
            )
        )
    return file


def nb_en_attente(session: Session) -> int:
    return len(
        session.exec(
            select(DemandeSuppressionCompte.id).where(
                DemandeSuppressionCompte.statut == StatutDemandeSuppression.ouverte.value
            )
        ).all()
    )


def traiter(
    session: Session, demande_id: int, admin: Utilisateur, background_tasks: BackgroundTasks
) -> DemandeSuppressionTraitee:
    """Efface le compte qui l'a demandé, par la purge de l'administration — sauf en démo."""
    demande = ou_404(session, DemandeSuppressionCompte, demande_id, "Demande")
    if demande.statut != StatutDemandeSuppression.ouverte.value:
        raise HTTPException(409, PAS_OUVERTE)
    user_id = demande.utilisateur_id
    if user_id == admin.id:
        raise HTTPException(400, "Votre propre demande se traite par un autre administrateur.")
    user = ou_404(session, Utilisateur, user_id, "Utilisateur")

    traitee = _effacer(session, demande, user, admin, background_tasks)
    return DemandeSuppressionTraitee(
        statut=traitee.statut,
        compte_efface=traitee.compte_efface,
        annonce=Annonce(ton="success", texte="Compte supprimé.")
        if traitee.compte_efface
        else Annonce(
            ton="info", texte="Démonstration : la demande est traitée, le compte est conservé."
        ),
    )

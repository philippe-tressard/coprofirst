"""Questions au règlement de copropriété — Ma résidence › Règlement (03/10/2026).

L'administration y joint les fichiers du règlement que l'assistant lit (Markdown),
par l'objet Pièces jointes standard ; on y pose une question, le conseil syndical
relit l'historique et publie une réponse relue dans la FAQ.

## Qui fait quoi (arbitré le 11/10/2026 — l'onglet quitte l'Espace CS)

| Geste | Qui |
|---|---|
| lire l'onglet, poser une question | copropriétaires (si l'usage leur est ouvert), conseil, admin — `require_questions_reglement` |
| lire une question | son AUTEUR, le conseil et l'admin — `question_reglement_visible`, ici et au fil d'activité |
| publier dans la FAQ | le conseil et l'admin |
| supprimer une question | son AUTEUR et l'admin (11/10/2026) — `peut_editer` |
| joindre ou retirer les fichiers du règlement, saisir leur provenance | l'admin |
| déclarer les noms protégés | l'admin |

Une citation ne montre un nom protégé qu'à l'administrateur : ce qu'un avis recopie du
texte réservé passe, à chaque lecture, par la réserve du document
(`utils/visibility/noms_proteges`).

Les fichiers se déposent par les routes des DOCUMENTS (catégorie
`texte_reglement`, réservée à l'admin par `visibility.CATEGORIES_ADMIN_SEUL`) :
ce routeur ne fait que dire à l'admin où les déposer (`categorie_id`). Les
autres lisent un lien vers le règlement publié dans la Fiche. Le copropriétaire
ne reçoit pas le modèle : il lit l'avis, pas son exploitation. Le coût d'un
appel ne sort plus d'ici (11/10/2026) — il se lit dans la consommation de
l'assistant (Admin › Assistant IA). L'écran masque, le serveur refuse (`standards/03` §1).

La logique vit dans `utils/question_reglement/` ; ce routeur ne fait que la servir.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, computed_field
from sqlmodel import Session, col, select

from app.auth.appartenance import exiger_objet_autorise
from app.auth.deps import (
    est_moderateur,
    peut_editer,
    peut_poser_questions_reglement,
    question_reglement_visible,
    require_admin,
    require_cs_or_admin,
    require_proprietaire,
    require_questions_reglement,
)
from app.database import get_session
from app.models.core import Utilisateur
from app.models.reglement import QuestionReglement
from app.models.roles import RoleUtilisateur
from app.routers.faq import FaqItemCreate, creer_entree
from app.schemas_communs import CorpsRecu
from app.utils.langue import LANGUE_PAR_DEFAUT, langue_de_la_requete
from app.utils.messages_api import formuler
from app.utils.limiter import LIMITE_APPEL_FACTURE, limiter
from app.utils.lecture import lire_objet
from app.utils.noms import nom_affiche
from app.utils.question_reglement.documents import lien_reglement
from app.utils.question_reglement.extraits import (
    CHAMPS_DU_TEXTE,
    renvois_sans_extrait,
    sans_renvois,
)
from app.utils.question_reglement.format import MAX_CARACTERES_QUESTION, VERDICTS, ton_verdict
from app.utils.question_reglement.noms_declares import (
    MAX_CARACTERES as MAX_CARACTERES_NOM,
)
from app.utils.question_reglement.noms_declares import (
    MAX_NOMS,
    enregistrer_noms_proteges,
    lire_noms_proteges,
)
from app.utils.question_reglement.redige import (
    CHAMPS_REDIGES,
    CHAMPS_REDIGES_EXTRAIT,
    masque_des_noms,
    redige_lu_par,
)
from app.utils.question_reglement.production import disponible, repondre
from app.utils.question_reglement.provenance import (
    MAX_CARACTERES as MAX_CARACTERES_PROVENANCE,
)
from app.utils.question_reglement.provenance import enregistrer_provenance, lire_provenance
from app.utils.question_reglement.texte import (
    CODE_CATEGORIE_AG,
    categorie,
    categorie_de_la_source,
    texte_disponible,
    texte_en_vigueur,
)
from app.utils.recuperer import ou_404
from app.utils.visibility import MasqueNoms, reserve_lue_par

router = APIRouter(prefix="/reglement", tags=["reglement"])


# ── Schémas propres à cet écran ────────────────────────────────────────────


class EtatReglement(BaseModel):
    """Ce que l'onglet lit en arrivant."""

    #: L'assistant peut-il répondre ? — décidé par le serveur.
    disponible: bool
    #: Un fichier Markdown lisible est-il joint ? — sans lui, pas de question.
    texte_disponible: bool
    #: Le règlement publié dans la Fiche, pour qui n'est pas l'administration.
    lien_reglement: Optional[str] = None
    #: Pour l'administration seule : la catégorie où joindre les fichiers.
    categorie_id: Optional[int] = None
    #: Pour l'administration seule : celle des décisions d'AG transcrites.
    categorie_ag_id: Optional[int] = None
    #: Pour l'administration seule : d'où vient le texte (« la numérisation du RCP… »).
    provenance: Optional[str] = None
    #: Pour l'administration seule : les noms qu'une citation ne montre qu'à elle.
    noms_proteges: Optional[list[str]] = None
    #: Ce que le champ de la question doit dire, dans la langue du lecteur (#4131) — le
    #: site et les apps l'affichent tel quel.
    avertissement_question: str


class ProvenanceUpdate(CorpsRecu):
    provenance: str = Field(min_length=1, max_length=MAX_CARACTERES_PROVENANCE)


class NomsProtegesUpdate(CorpsRecu):
    noms: list[Annotated[str, Field(max_length=MAX_CARACTERES_NOM)]] = Field(max_length=MAX_NOMS)


class AccesReglement(BaseModel):
    """L'onglet doit-il se montrer à ce copropriétaire ?"""

    acces: bool


class ExtraitRead(BaseModel):
    citation: str
    reference: str = ""
    apport: str = ""
    verifie: bool
    page: Optional[str] = None
    acte: Optional[str] = None
    #: `reglement` ou `ag` — déduit par le code (`extraits.source_de`).
    source: Optional[str] = None
    #: Le chapitre, puis la section qui le contiennent (le « § » du recueil) — déduit
    #: du texte par le code, `None` dans un avis d'avant le 08/11/2026.
    rubrique: Optional[str] = None
    #: Par quoi l'avis le cite : `R1`, `AG2` — `None` dans un avis d'avant.
    renvoi: Optional[str] = None


class QuestionCreate(CorpsRecu):
    question: str = Field(min_length=1, max_length=MAX_CARACTERES_QUESTION)


class QuestionReglementRead(BaseModel):
    id: int
    question: str
    verdict: str
    verdict_libelle: str
    reponse: str
    #: Les sections (29/10/2026) — vides dans un avis plus ancien.
    selon_reglement: Optional[str] = None
    selon_ag: Optional[str] = None
    synthese: Optional[str] = None
    reserves: Optional[str] = None
    extraits: list[ExtraitRead]
    texte_id: int
    #: La réponse a-t-elle lu le texte EN VIGUEUR ? — sinon l'écran le signale.
    texte_en_vigueur: bool
    #: D'où vient le texte lu — celle de la question, sinon l'actuelle.
    provenance: Optional[str] = None
    auteur_nom: Optional[str] = None
    #: Le modèle — rendu au conseil et à l'admin seulement.
    modele: Optional[str] = None
    faq_item_id: Optional[int] = None
    #: Ce lecteur peut-il la supprimer ? — son auteur et l'admin ; l'écran
    #: montre la corbeille d'après le serveur, il ne recalcule rien.
    peut_supprimer: bool = False
    cree_le: datetime

    @computed_field
    @property
    def reponse_sans_renvois(self) -> str:
        """La synthèse sans ses « [R2] » — l'aperçu de la carte et la FAQ la lisent
        ainsi (la règle est ici : le site et l'app iOS montrent la même)."""
        return sans_renvois(self.reponse)

    @computed_field
    @property
    def renvois_sans_extrait(self) -> list[str]:
        """Les renvois que l'avis cite sans extrait derrière — l'écran le dit."""
        textes = [self.reponse, self.selon_reglement, self.selon_ag, self.reserves]
        return renvois_sans_extrait(textes, [e.model_dump() for e in self.extraits])

    @computed_field
    @property
    def verdict_ton(self) -> Literal["succes", "danger", "alerte", "neutre", "incertain"]:
        """Ce que la capsule du verdict signale (#2505) — `format.TONS_VERDICT`."""
        return ton_verdict(self.verdict)

    class Config:
        from_attributes = True


# ── Lectures ───────────────────────────────────────────────────────────────


def _noms(session: Session, ids: set[Optional[int]]) -> dict[int, str]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    gens = session.exec(select(Utilisateur).where(col(Utilisateur.id).in_(ids))).all()
    return {u.id: nom_affiche(u.prenom, u.nom) for u in gens}


def _extrait_lu(
    user: Utilisateur, q: QuestionReglement, extrait: dict, masque: MasqueNoms
) -> ExtraitRead:
    """L'extrait tel que CE lecteur le lit : ce qu'il recopie du texte réservé passe par
    la réserve de sa catégorie, ce que l'assistant en dit par celles de l'avis — à la
    lecture, donc les avis déjà rendus aussi."""
    recopie = {champ: extrait.get(champ) for champ in CHAMPS_DU_TEXTE}
    code = categorie_de_la_source(extrait.get("source"))
    redige = {champ: extrait.get(champ) for champ in CHAMPS_REDIGES_EXTRAIT}
    return ExtraitRead(
        **(
            extrait
            | reserve_lue_par(user, code, recopie, masque)
            | redige_lu_par(user, q, redige, masque)
        )
    )


def _lire_questions(
    session: Session, lignes: list[QuestionReglement], user: Utilisateur, langue: str
) -> list[QuestionReglementRead]:
    en_vigueur = texte_en_vigueur(session)
    actuelle = lire_provenance(session)
    noms = _noms(session, {q.auteur_id for q in lignes})
    masque = masque_des_noms(session, langue)
    #  Le modèle regarde qui paie l'appel, pas qui lit l'avis.
    exploitation = est_moderateur(user)
    return [
        lire_objet(
            QuestionReglementRead,
            q,
            verdict_libelle=VERDICTS.get(q.verdict, q.verdict),
            **redige_lu_par(user, q, {c: getattr(q, c) for c in CHAMPS_REDIGES}, masque),
            extraits=[_extrait_lu(user, q, e, masque) for e in json.loads(q.extraits_json or "[]")],
            texte_en_vigueur=bool(en_vigueur and en_vigueur.id == q.texte_id),
            provenance=q.provenance or actuelle,
            auteur_nom=noms.get(q.auteur_id),
            modele=q.modele if exploitation else None,
            peut_supprimer=peut_editer(q, user),
        )
        for q in lignes
    ]


@router.get("/acces", response_model=AccesReglement)
def acces(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_proprietaire),
):
    """L'onglet se montre-t-il ? — Ma résidence le demande pour le masquer au
    copropriétaire quand l'usage ne lui est pas ouvert. Le même prédicat refuse
    les autres routes : l'onglet et le serveur ne peuvent pas diverger."""
    return AccesReglement(acces=peut_poser_questions_reglement(user, session))


@router.get("", response_model=EtatReglement)
def etat(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_questions_reglement),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """L'assistant est-il prêt, un texte est-il joint, où lire le règlement ?
    — rien de la configuration, et les fichiers à l'administration seule."""
    admin = user.has_role(RoleUtilisateur.admin)
    cat = categorie(session) if admin else None
    cat_ag = categorie(session, CODE_CATEGORIE_AG) if admin else None
    return EtatReglement(
        disponible=disponible(session),
        texte_disponible=texte_disponible(session),
        lien_reglement=None if admin else lien_reglement(session, user),
        categorie_id=cat.id if cat else None,
        categorie_ag_id=cat_ag.id if cat_ag else None,
        provenance=lire_provenance(session) if admin else None,
        noms_proteges=lire_noms_proteges(session) if admin else None,
        avertissement_question=formuler(
            "Votre question part telle quelle à l'assistant : n'y mettez ni nom ni autre donnée personnelle.",
            langue_de_la_requete(request),
            section="lectures",
        ),
    )


@router.put("/provenance", response_model=EtatReglement)
def modifier_provenance(
    body: ProvenanceUpdate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """La provenance du texte, que chaque avis cite (« d'après … ») — l'administration
    la saisit avec les fichiers qu'elle joint. Rend l'état de l'onglet relu."""
    enregistrer_provenance(session, body.provenance)
    return etat(session, user, request)


@router.put("/noms-proteges", response_model=EtatReglement)
def modifier_noms_proteges(
    body: NomsProtegesUpdate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les noms qu'une citation ne montre qu'à l'administration — elle les déclare avec
    les fichiers qu'elle joint. Rend l'état de l'onglet relu."""
    enregistrer_noms_proteges(session, body.noms)
    return etat(session, user, request)


@router.get("/questions", response_model=list[QuestionReglementRead])
def lister_questions(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_questions_reglement),
):
    """L'historique, la plus récente d'abord — une question déjà posée ne se repaie pas.

    Le conseil et l'administration lisent toutes les questions ; un copropriétaire,
    les SIENNES seulement : une question dit souvent ce qu'on envisage chez soi.
    Le fil d'activité les filtre par le même prédicat (`flux/reglement.py`)."""
    lignes = session.exec(
        select(QuestionReglement).order_by(
            col(QuestionReglement.cree_le).desc(), col(QuestionReglement.id).desc()
        )
    ).all()
    #  La liste FILTRE par le prédicat du lecteur, jamais par sa copie en SQL
    #  (`test_regles_acces_centralisees.py`) : la table est courte.
    lignes = [q for q in lignes if question_reglement_visible(q, user, session)]
    return _lire_questions(session, list(lignes), user, langue_de_la_requete(request))


# ── Gestes ─────────────────────────────────────────────────────────────────


@router.post(
    "/questions",
    response_model=QuestionReglementRead,
    status_code=201,
    summary="Poser une question au règlement (copropriétaires, CS, admin)",
)
@limiter.limit(LIMITE_APPEL_FACTURE)
async def poser_question(
    request: Request,
    body: QuestionCreate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_questions_reglement),
):
    """🔴 Le geste est manuel et facturé : rien d'autre n'appelle cette route
    que le bouton « Poser la question ». Les limites d'appels de l'usage
    (par heure et par personne, par mois) valent pour tous, conseil compris."""
    ligne = await repondre(session, body.question, user.id)
    #  La relecture hors de la boucle (#3481) : la ligne commitée s'y relirait.
    langue = langue_de_la_requete(request)
    return (await run_in_threadpool(_lire_questions, session, [ligne], user, langue))[0]


@router.post("/questions/{question_id}/faq", response_model=QuestionReglementRead)
def publier_dans_la_faq(
    request: Request,
    question_id: int,
    body: FaqItemCreate,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Publie dans la FAQ la réponse RELUE — le texte envoyé est celui que le
    conseil a corrigé, jamais la réponse brute de l'assistant. Une entrée de FAQ
    ne porte aucun auteur ; c'est au conseil de retirer de la question ce qui
    désignerait qui l'a posée. La FAQ se lit par tous, au-delà de l'auteur : la
    question et la réponse y entrent comme les lit qui ne franchit pas la réserve, leurs
    noms protégés masqués (`question_reglement/redige`)."""
    q = ou_404(session, QuestionReglement, question_id, "Question")
    if q.faq_item_id:
        raise HTTPException(409, "Cette réponse est déjà publiée dans la FAQ.")
    masque = masque_des_noms(session, LANGUE_PAR_DEFAUT)
    publiee = redige_lu_par(None, q, {"question": body.question, "reponse": body.reponse}, masque)
    item = creer_entree(session, body.model_copy(update=publiee))
    q.faq_item_id = item.id
    session.add(q)
    session.commit()
    session.refresh(q)
    return _lire_questions(session, [q], user, langue_de_la_requete(request))[0]


@router.delete("/questions/{question_id}", status_code=204)
def supprimer_question(
    question_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_questions_reglement),
):
    """Efface une question et sa réponse — son AUTEUR, ou l'administration.

    Ouvert à l'auteur le 11/10/2026 : *« un auteur peut supprimer sa réponse dans
    la rubrique règlement »*. La règle est celle de `peut_editer` — l'auteur, et
    l'admin pour arbitrer ; pas le conseil syndical, qui relit et publie, mais
    n'efface pas la question d'un autre. Supprimée, elle quitte aussi le fil
    d'activité, qui lit la table. L'entrée de FAQ née de la réponse, elle, reste :
    c'est un contenu publié, qui se retire depuis la FAQ."""
    question = exiger_objet_autorise(
        session,
        QuestionReglement,
        question_id,
        "Question",
        user,
        peut_editer,
        refus="Seuls son auteur et l'administration suppriment une question.",
    )
    session.delete(question)
    session.commit()


#  Les transcriptions des PV d'AG, à l'administration (29/10/2026) — routes à segment
#  FIXE (`/transcriptions/…`), sans conflit avec `/questions/{id}`.
from app.routers.reglement_transcriptions import router as _transcriptions  # noqa: E402

router.include_router(_transcriptions)

"""Le cycle de vie d'un bail — le créer, le lire, le corriger, le terminer.

Y est jointe la RECHERCHE d'un locataire inscrit : elle ne sert qu'ici, au
moment de rattacher un compte à un bail qu'on crée ou qu'on corrige.

⚠️ `ObjetOut` et `BailOut` viennent de `commun` : ce sont les schémas que les
quatre modules partagent. Les redéclarer donnerait deux formes de la même
réponse, libres de diverger au premier champ ajouté.
"""

import re
from typing import Collection, List, Optional

from app.utils import horloge

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session, col, func, or_, select

from app.auth.adresse_compte import adresse_masquee, compte_par_adresse
from app.auth.deps import require_cs_or_admin, require_proprietaire
from app.database import get_session
from app.models.bailleur import NatureGeste
from app.models.core import (
    LocationBail,
    StatutBail,
    Utilisateur,
)
from app.utils.historique_bail import (
    Parole,
    changement,
    etat,
    tracer,
    tracer_correction,
    tracer_creation,
)
from app.utils.lecture import lire_objet
from app.utils.limiter import LIMITE_RECHERCHE_DE_PERSONNES, limiter
from app.utils.recuperer import ou_404, ou_rien, present_ou_404
from app.schemas_nom_servi import NomServi

from .commun import BailCreateMulti, BailOut, BailTerminer, BailUpdate, lire_baux
from app.auth.deps import est_moderateur, est_rattache_au_lot
from app.utils.bailleur_du_lot import bailleur_du_lot
from app.utils.locataire_du_bail import (
    COORDONNEES_SAISIES,
    detacher_compte,
    effacer_contact,
    rattacher_compte,
)
from app.utils.rattachement_locataire import delier_locataire
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.acces_bail import adopter_declares, objets_remis, rendre_au_bailleur
from app.utils.acces_passation import laisser_a_son_autre_bail, rendre_a_la_fin
from app.auth.appartenance import (
    clause_locataire_designable,
    est_locataire_designable,
    exiger_bail_du_bailleur,
    exiger_lot_du_bailleur,
)

router = APIRouter()

# ── Routes baux ──────────────────────────────────────────────────────────────


@router.get("/mes-baux", response_model=List[BailOut])
def mes_baux(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    baux = session.exec(
        select(LocationBail)
        .where(LocationBail.bailleur_id == user.id)
        .order_by(LocationBail.cree_le.desc())
    ).all()
    return lire_baux(session, baux)


@router.get("/tous-les-baux", response_model=List[BailOut])
def tous_les_baux(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Admin / CS : tous les baux qui ONT un bailleur (tous statuts).

    ⚠️ Divergence déclarée (#3778) : les baux sans bailleur — le locataire arrivant
    saisi par le conseil sur le lot d'un copropriétaire sans compte — n'y sont pas.
    Les apps publiées lisent cette route et décodent `bailleur_id` comme un entier ;
    le site lit `GET /bailleur/baux-du-conseil`, qui les sert tous.
    """
    return lire_baux(
        session,
        session.exec(
            select(LocationBail)
            .where(LocationBail.bailleur_id.is_not(None))  # type: ignore[union-attr]
            .order_by(LocationBail.cree_le.desc())
        ).all(),
    )


@router.delete("/baux/{bail_id}", status_code=204)
def supprimer_bail(
    bail_id: int,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Admin / CS : supprimer un bail et ses objets associés."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    #  Libérer les accès confiés au locataire — la même règle qu'à la fin du bail.
    rendre_au_bailleur(session, bail, acteur_id=user.id)
    #  L'historique survit au bail (#3974) : ce geste-ci en est la dernière ligne.
    tracer(session, bail, NatureGeste.supprime, user.id)
    # Supprimer les objets remis
    for obj in objets_remis(session, bail_id):
        session.delete(obj)
    session.delete(bail)
    session.commit()


#  🔴 `POST /bailleur/lots/{lot_id}/bail` A ÉTÉ RETIRÉ le 12/09/2026 (#932).
#
#  C'était `creer_bail_multi` **recopié pour un seul lot** : même garde « ce lot
#  a déjà un bail en cours », même construction du `LocationBail`, à la boucle
#  près. Deux copies d'un même invariant divergent, et celle-ci n'avait aucun
#  appelant — masquée dans le relevé par l'homonyme `creerBailMulti`.
#
#  Créer un bail sur UN lot, c'est `POST /bailleur/baux/creer-multi` avec un seul
#  `lot_ids`. Une seule garde, une seule construction.


def bail_avec_bailleur(session: Session, bail_id: int, user: Utilisateur) -> LocationBail:
    """Le bail, s'il est le vôtre (`exiger_bail_du_bailleur`) ET qu'il a un bailleur — **409** sinon.

    Un bail sans bailleur (#3778) ne se lit ni ne se corrige par ces routes, que les
    apps publiées décodent avec un bailleur obligatoire : le conseil passe par
    `/bailleur/arrivants/{id}`.
    """
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    if bail.bailleur_id is None:
        raise HTTPException(
            status_code=409,
            detail="Ce bail n'a pas de bailleur inscrit : il se gère comme un nouvel arrivant",
        )
    return bail


def bailleur_du_bail_cree(session: Session, lot, user: Utilisateur) -> Optional[int]:
    """Qui est le bailleur d'un bail que CE compte pose sur ce lot.

    Le copropriétaire du lot, c'est lui. Le conseil, sur le lot d'un autre : le seul
    copropriétaire inscrit du lot (`utils/bailleur_du_lot`), ou personne — jamais le
    membre du conseil qui saisit (il devenait jusqu'ici le bailleur du lot d'un autre).
    """
    if est_rattache_au_lot(user, lot.id, comme=TYPES_COPROPRIETAIRES) or not est_moderateur(user):
        return user.id
    return bailleur_du_lot(session, lot.id)


def modifier_bail(
    session: Session, bail: LocationBail, data: BailUpdate, acteur: Utilisateur
) -> None:
    """Corriger un bail — par la porte unique du locataire (`utils/locataire_du_bail`).

    Un compte rattaché fait foi : les coordonnées envoyées avec lui sont ignorées.
    Désigner `locataire_id: null` détache le compte, et ce qui est saisi redevient
    le locataire. Ne committe pas.
    """
    avant = etat(bail)
    champs = data.model_dump(exclude_unset=True)
    if "locataire_id" in champs:
        compte = champs.pop("locataire_id")
        if compte is None:
            detacher_compte(bail)
    else:
        compte = bail.locataire_id
    if compte is not None:
        for champ in COORDONNEES_SAISIES:
            champs.pop(champ, None)
    for k, v in champs.items():
        setattr(bail, k, v)
    rattacher_compte(bail, compte)
    tracer_correction(session, bail, avant, acteur.id)
    bail.mis_a_jour_le = horloge.maintenant()
    session.add(bail)


def terminer(
    session: Session,
    bail: LocationBail,
    date_sortie,
    acteur: Utilisateur,
    lots_remplaces: Collection[int] = (),
    parole: Optional[Parole] = None,
) -> list[tuple[str, object]]:
    """Terminer un bail : ses badges reviennent au bailleur (`utils/acces_passation`), le courriel
    et le téléphone du locataire s'effacent, son nom reste (`effacer_contact`). Rend les badges
    revenus. Ne committe pas.

    Le badge d'un AUTRE lot, que ce locataire loue encore, lui reste (#3968) — sauf si ce lot
    est de `lots_remplaces`, loués à un autre dans la même saisie : il suivra leur bail.

    `parole` : c'est le LOCATAIRE qui rend le lot, avec son motif (#4055). Parti, il n'est plus
    « locataire du lot » : son lien s'éteint — au remplacement, `enregistrer_arrivant` en juge."""
    rendus = rendre_a_la_fin(session, bail, acteur.id)
    effacer_contact(bail)
    bail.statut = StatutBail.termine
    bail.date_sortie_reelle = date_sortie or horloge.aujourd_hui()
    bail.mis_a_jour_le = horloge.maintenant()
    session.add(bail)
    tracer(
        session,
        bail,
        NatureGeste.rendu_par_locataire if parole else NatureGeste.termine,
        acteur.id,
        [changement("date_sortie_reelle", None, bail.date_sortie_reelle)],
        parole=parole or Parole(),
    )
    if bail.locataire_id and bail.lot_id not in lots_remplaces:
        delier_locataire(session, bail.locataire_id, bail.lot_id)
    ailleurs = [(cle, o) for cle, o in rendus if o.lot_id not in lots_remplaces]
    laisser_a_son_autre_bail(session, ailleurs, bail, acteur)
    return rendus


def exiger_locataire(
    session: Session, locataire_id: Optional[int], *, deja: Optional[int] = None
) -> None:
    """Le compte désigné comme locataire est de ceux que la recherche rendrait — **404** sinon.

    Le locataire d'un bail devient porteur des badges remis à CE lot (#1535). Le
    bailleur le choisit parmi ce que la recherche lui ouvre (`search-locataire`,
    ses suggestions) : un compte locataire, jamais un compte technique —
    `appartenance.est_locataire_designable`, la même règle. Hors de ce périmètre,
    la réponse est celle d'un compte inexistant (claude-config#656).

    `deja` : le locataire que le bail porte déjà. L'écran de correction le renvoie
    avec chaque modification ; il a pu y être rattaché par le serveur
    (`auto_match_service`, `rattachement_bailleur`) ou changer de statut depuis —
    ce n'est pas une désignation nouvelle, et il reste admis.
    """
    if locataire_id is None or locataire_id == deja:
        return
    compte = ou_rien(session, Utilisateur, locataire_id)
    designable = compte is not None and est_locataire_designable(session, compte.id)
    present_ou_404(compte if designable else None, "Locataire introuvable")


@router.post("/baux/creer-multi", response_model=List[BailOut], status_code=201)
@limiter.limit(LIMITE_RECHERCHE_DE_PERSONNES)
def creer_bail_multi(
    request: Request,
    data: BailCreateMulti,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    """Créer un bail sur plusieurs lots en une seule opération."""
    if not data.lot_ids:
        raise HTTPException(status_code=422, detail="Au moins un lot est requis")

    #  🔒 « Ce lot est-il le vôtre ? » AVANT toute écriture, pour TOUS les lots :
    #  la demande est refusée entière, jamais un bail posé à moitié (#1535).
    lots = [exiger_lot_du_bailleur(session, lot_id, user) for lot_id in data.lot_ids]
    exiger_locataire(session, data.locataire_id)

    created: List[LocationBail] = []
    now = horloge.maintenant()
    for lot in lots:
        bail_actif = session.exec(
            select(LocationBail).where(
                LocationBail.lot_id == lot.id,
                LocationBail.statut.in_([StatutBail.actif, StatutBail.en_cours_sortie]),
            )
        ).first()
        if bail_actif:
            raise HTTPException(
                status_code=409,
                detail=f"Le lot {lot.numero} a déjà un bail en cours",
            )
        bailleur_id = bailleur_du_bail_cree(session, lot, user)
        if bailleur_id is None:
            raise HTTPException(
                status_code=409,
                detail="Ce lot n'a pas de copropriétaire inscrit : enregistrez un nouvel arrivant",
            )
        bail = LocationBail(
            lot_id=lot.id,
            bailleur_id=bailleur_id,
            locataire_nom=data.locataire_nom,
            locataire_prenom=data.locataire_prenom,
            locataire_email=data.locataire_email,
            locataire_telephone=data.locataire_telephone,
            date_entree=data.date_entree,
            date_sortie_prevue=data.date_sortie_prevue,
            notes=data.notes,
            statut=StatutBail.actif,
            cree_le=now,
            mis_a_jour_le=now,
        )
        #  Un compte désigné fait foi : la saisie qui l'accompagne s'efface (#3778).
        #  Il n'est posé QUE là : déjà sur le bail, la porte n'aurait rien effacé (#3303).
        rattacher_compte(bail, data.locataire_id)
        session.add(bail)
        created.append(bail)
    session.flush()
    for bail in created:
        tracer_creation(session, bail, user.id)
        adopter_declares(session, bail)
    session.commit()
    for b in created:
        session.refresh(b)
    return lire_baux(session, created)


@router.get("/baux/{bail_id}", response_model=BailOut)
def get_bail(
    bail_id: int,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    return lire_baux(session, [bail_avec_bailleur(session, bail_id, user)])[0]


@router.patch("/baux/{bail_id}", response_model=BailOut)
@limiter.limit(LIMITE_RECHERCHE_DE_PERSONNES)
def update_bail(
    request: Request,
    bail_id: int,
    data: BailUpdate,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    bail = bail_avec_bailleur(session, bail_id, user)
    exiger_locataire(session, data.locataire_id, deja=bail.locataire_id)
    modifier_bail(session, bail, data, user)
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail])[0]


@router.post("/baux/{bail_id}/terminer", response_model=BailOut)
def terminer_bail(
    bail_id: int,
    data: BailTerminer,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    bail = bail_avec_bailleur(session, bail_id, user)
    terminer(session, bail, data.date_sortie_reelle, user)
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail])[0]


# ── Recherche locataire inscrit ────────────────────────────────────────────────


class LocataireInfo(NomServi):
    """Un compte locataire proposé au bailleur — son adresse MASQUÉE (#2153).

    L'adresse entière servait d'annuaire : tout copropriétaire balayait `q=aa`,
    `q=ab`… et repartait avec le nom et l'adresse de chaque compte. Masquée, elle
    suffit à distinguer deux homonymes ; le bailleur qui la connaît la saisit.
    """

    id: int
    nom: str
    prenom: str
    email_masque: str
    actif: bool

    class Config:
        from_attributes = True


def _info(u: Utilisateur) -> LocataireInfo:
    return lire_objet(LocataireInfo, u, email_masque=adresse_masquee(u.email))


#  « Ce compte peut-il être le locataire d'un bail ? » — `appartenance.clause_locataire_designable`
#  (#2153) : la recherche portait sur tous les comptes — conseil, administration,
#  syndic, autres copropriétaires. La recherche, ses suggestions et la désignation
#  au bail (`exiger_locataire`) lisent la même règle.


@router.get("/locataires-suggeres", response_model=List[LocataireInfo])
def locataires_suggeres(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    """Locataires inscrits qui ont déclaré ce bailleur dans leur nom_proprietaire.

    🔴 Sur le NOM du bailleur, mot pour mot (#2153). Un mot quelconque du prénom
    OU du nom, cherché comme sous-chaîne, suffisait : un bailleur prénommé
    « Jean » recevait tout locataire dont le propriétaire déclaré s'appelait
    « Jean … » — et son adresse avec.
    """
    mots_du_nom = {m for m in (user.nom or "").lower().split() if len(m) > 2}
    if not mots_du_nom:
        return []
    candidats = session.exec(
        select(Utilisateur).where(
            clause_locataire_designable(),
            Utilisateur.nom_proprietaire.isnot(None),  # type: ignore[attr-defined]
        )
    ).all()
    return [
        _info(u)
        for u in candidats
        if u.nom_proprietaire
        and mots_du_nom & set(re.findall(r"[\w-]+", u.nom_proprietaire.lower()))
    ]


#: En dessous, un MORCEAU de nom ne montre personne : seul un nom ou un prénom entier
#: répond (« Li », « Bo »). L'écran n'interroge pendant la frappe qu'à partir de là.
LETTRES_MINIMUM_PARTIEL = 3


@router.get("/search-locataire", response_model=List[LocataireInfo])
@limiter.limit(LIMITE_RECHERCHE_DE_PERSONNES)
def search_locataire(
    request: Request,
    q: str,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    """Chercher un compte LOCATAIRE par adresse exacte ou nom/prénom, pour un bail.

    🔴 Ni l'annuaire de la résidence, ni ses adresses (#2153) : seuls les comptes
    locataires sont cherchés, et leur adresse revient masquée. Jamais un compte
    technique (#1985) : il n'est le locataire de personne. Sous
    `LETTRES_MINIMUM_PARTIEL`, il faut le nom ou le prénom ENTIER ; les caractères
    saisis sont pris à la lettre.
    """
    q = q.strip()
    if not q:
        return []
    if "@" in q:
        # Recherche exacte par email
        trouve = compte_par_adresse(session, q)
        ok = trouve is not None and est_locataire_designable(session, trouve.id)
        results = [trouve] if ok else []
    else:
        # Par nom ou prénom, sans les majuscules : un morceau, ou l'entier s'il est court
        colonnes = (col(Utilisateur.nom), col(Utilisateur.prenom))
        if len(q) < LETTRES_MINIMUM_PARTIEL:
            conditions = [func.lower(c) == func.lower(q) for c in colonnes]
        else:
            conditions = [c.icontains(q, autoescape=True) for c in colonnes]
        results = session.exec(
            select(Utilisateur)
            .where(or_(*conditions))
            .where(clause_locataire_designable())
            .limit(10)
        ).all()
    return [_info(u) for u in results]

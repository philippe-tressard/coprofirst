"""La communauté à la une d'un écran de hall — sa porte de sortie vers le hall (#3160).

## 🔴 Un lieu lu par tous (`standards/03` §2 bis)

L'écran montre trois tuiles, chacune avec un QR code qui ouvre l'élément sur le
téléphone : le sondage en cours, l'idée la plus soutenue, une petite annonce. L'écran
n'écrit RIEN ; on vote, on soutient, on répond dans l'app ou sur le site, connecté.
`GET /sondages`, `/idees` et `/annonces` servent auteurs, contacts, réponses et votes de
la personne : ce module ne les relit pas, il CHOISIT les objets et construit leur forme
servie en liste blanche (`extra="forbid"`), comme `utils/ecran_affiches`.

- **Lu de tous** : un sondage hors de `visibility.sondage_hors_du_groupe` (périmètre
  par défaut, Destinataires « Tous ») ; une idée ou une annonce hors de
  `visibility.ciblage_hors_du_hall`, dont le périmètre couvre celui de l'écran
  (`ecran_affiches.couvre_l_ecran`, défaut fermé). 🔒 `test_ecrans_communaute.py` prouve,
  profil par profil, que l'objet servi est lu de chaque résident du périmètre.
- **Ce que le Fil retire aussi** : la carte masquée par l'administrateur (`FluxMasque`,
  `sond_`, `idee_`, `ann_`) et l'archivage effectif (`est_archivable`).
- **Jamais** d'auteur, de contact (`contact_visible`, l'adresse), de réponse ni de vote
  d'une personne. Les résultats d'un sondage ne sortent que si sa règle le permet
  (`resultats_sondage_visibles`) — sinon le nombre de votants seul ; une réponse libre,
  jamais.
- **À la une** — décidé ici, jamais par l'écran : le sondage ouvert le plus récent ;
  l'idée ouverte ou retenue la plus soutenue (puis la plus récente) ; l'annonce en cours
  la plus récente. Une de chaque, arbitré le 28/11/2026, à confirmer par Philippe
  (l'option la plus fermée) — comme les petites annonces au hall, sans auteur ni contact.
  Une tuile sans contenu est ABSENTE de la réponse (`None`).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlmodel import Session, select

from app.models.communaute import FluxMasque
from app.models.core import Idee, OptionSondage, PetiteAnnonce, Sondage, VoteIdee, VoteSondage
from app.models.ecrans import Ecran
from app.utils import horloge
from app.utils.archivage import est_archivable, seuil_archivage_jours
from app.utils.ecran_affiches import codes_cibles, couvre_l_ecran, image_par_rang
from app.utils.etat_affaire import libelle_etat
from app.utils.fichiers import est_image
from app.utils.liens import lien_element, lien_sondage
from app.utils.photos import parse_photos
from app.utils.prix_annonce import prix_euros
from app.utils.valeurs import valeur
from app.utils.visibility import (
    ciblage_hors_du_hall,
    resultats_sondage_visibles,
    sondage_clos,
    sondage_hors_du_groupe,
)

#: Les états d'une idée qui peuvent paraître à la une : encore à soutenir, ou retenue.
ETATS_IDEE_A_LA_UNE = ("ouverte", "retenue")


class OptionEcran(BaseModel):
    model_config = ConfigDict(extra="forbid")

    libelle: str
    nb_votes: int


class SondageEcran(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    question: str
    cloture_le: Optional[datetime]
    nb_votants: int
    #: Les options et leurs décomptes, si la règle du sondage les laisse sortir ; sinon `None`.
    options: Optional[list[OptionEcran]]
    lien: str


class IdeeEcran(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    titre: str
    statut: str
    statut_libelle: str
    nb_votes: int
    lien: str


class AnnonceEcran(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    titre: str
    #: `vente` | `don` | `recherche`.
    type_annonce: str
    #: En euros, pour une vente ; `None` sinon.
    prix: Optional[float]
    gratuit: bool
    negociable: bool
    #: Les chemins de ses photos dans l'API, à lire avec le jeton de l'écran.
    photos: list[str]
    lien: str


class CommunauteEcran(BaseModel):
    """Les trois tuiles ; une tuile sans contenu est `None`, et l'écran se recompose sans elle."""

    model_config = ConfigDict(extra="forbid")

    sondage: Optional[SondageEcran]
    idee: Optional[IdeeEcran]
    annonce: Optional[AnnonceEcran]


def _masques(session: Session) -> set[str]:
    return set(session.exec(select(FluxMasque.item_id)).all())


def lu_de_tous(objet: Sondage | Idee | PetiteAnnonce, ecran: Ecran) -> bool:
    """Tout résident du périmètre de l'écran lit-il cet objet ? Défaut fermé.

    Le sondage a sa règle de lieu lu par tous, plus fermée (`sondage_hors_du_groupe` :
    il fait voter) ; l'idée et l'annonce, la leur (`ciblage_hors_du_hall`).
    """
    ferme = (
        sondage_hors_du_groupe(objet) if isinstance(objet, Sondage) else ciblage_hors_du_hall(objet)
    )
    return not ferme and couvre_l_ecran(codes_cibles(objet.perimetre_cible), ecran)


def _sondage(session: Session, ecran: Ecran, masques: set[str]) -> Optional[SondageEcran]:
    maintenant = horloge.maintenant()
    seuil = seuil_archivage_jours(session)
    candidats = session.exec(
        select(Sondage).order_by(Sondage.cree_le.desc(), Sondage.id.desc())  # type: ignore[union-attr]
    ).all()
    choisi = next(
        (
            s
            for s in candidats
            if f"sond_{s.id}" not in masques
            and not sondage_clos(s, maintenant)
            and not est_archivable("sondage", s, seuil_jours=seuil, maintenant=maintenant)
            and lu_de_tous(s, ecran)
        ),
        None,
    )
    if choisi is None:
        return None
    nb_votants = session.exec(
        select(func.count(func.distinct(VoteSondage.user_id))).where(
            VoteSondage.sondage_id == choisi.id
        )
    ).one()
    options = None
    #  Le sondage à la une est ouvert : la clôture vaut « non ».
    if resultats_sondage_visibles(choisi.resultats_publics, False):
        decomptes = dict(
            session.exec(
                select(VoteSondage.option_id, func.count(VoteSondage.id))
                .where(VoteSondage.sondage_id == choisi.id)
                .group_by(VoteSondage.option_id)
            ).all()
        )
        lignes = session.exec(
            select(OptionSondage)
            .where(OptionSondage.sondage_id == choisi.id)
            .order_by(OptionSondage.ordre, OptionSondage.id)
        ).all()
        options = [OptionEcran(libelle=o.libelle, nb_votes=decomptes.get(o.id, 0)) for o in lignes]
    return SondageEcran(
        id=choisi.id,
        question=choisi.question,
        cloture_le=choisi.cloture_le,
        nb_votants=nb_votants,
        options=options,
        lien=lien_sondage(choisi.id),
    )


def _idee(session: Session, ecran: Ecran, masques: set[str]) -> Optional[IdeeEcran]:
    maintenant = horloge.maintenant()
    seuil = seuil_archivage_jours(session)
    candidates = [
        i
        for i in session.exec(select(Idee).where(Idee.statut.in_(ETATS_IDEE_A_LA_UNE))).all()  # type: ignore[attr-defined]
        if f"idee_{i.id}" not in masques
        and not est_archivable("idee", i, seuil_jours=seuil, maintenant=maintenant)
        and lu_de_tous(i, ecran)
    ]
    if not candidates:
        return None
    votes = dict(
        session.exec(
            select(VoteIdee.idee_id, func.count(VoteIdee.id))
            .where(VoteIdee.idee_id.in_([i.id for i in candidates]))  # type: ignore[attr-defined]
            .group_by(VoteIdee.idee_id)
        ).all()
    )
    choisie = max(candidates, key=lambda i: (votes.get(i.id, 0), i.cree_le, i.id))
    return IdeeEcran(
        id=choisie.id,
        titre=choisie.titre,
        statut=choisie.statut,
        statut_libelle=libelle_etat(choisie.statut),
        nb_votes=votes.get(choisie.id, 0),
        lien=lien_element("idee", choisie.id),
    )


def _photos_annonce(annonce: PetiteAnnonce) -> list[str]:
    return [u for u in parse_photos(annonce.photos_json) if est_image(u)]


def chemin_photo_annonce(annonce_id: int, rang: int) -> str:
    """Le chemin d'une photo d'annonce à la une — la seule adresse que l'écran reçoit."""
    return f"/ecrans/moi/communaute/annonces/{annonce_id}/photos/{rang}"


def _annonce_a_la_une(session: Session, ecran: Ecran, masques: set[str]) -> Optional[PetiteAnnonce]:
    maintenant = horloge.maintenant()
    seuil = seuil_archivage_jours(session)
    candidates = session.exec(
        select(PetiteAnnonce)
        .where(PetiteAnnonce.statut == "en_cours")
        .order_by(PetiteAnnonce.cree_le.desc(), PetiteAnnonce.id.desc())  # type: ignore[union-attr]
    ).all()
    return next(
        (
            a
            for a in candidates
            if f"ann_{a.id}" not in masques
            and not est_archivable("annonce", a, seuil_jours=seuil, maintenant=maintenant)
            and lu_de_tous(a, ecran)
        ),
        None,
    )


def _annonce(annonce: Optional[PetiteAnnonce]) -> Optional[AnnonceEcran]:
    if annonce is None:
        return None
    type_annonce = str(valeur(annonce.type_annonce))
    return AnnonceEcran(
        id=annonce.id,
        titre=annonce.titre,
        type_annonce=type_annonce,
        prix=prix_euros(annonce) if type_annonce == "vente" else None,
        gratuit=type_annonce == "don",
        negociable=bool(annonce.negotiable),
        photos=[chemin_photo_annonce(annonce.id, r) for r in range(len(_photos_annonce(annonce)))],
        lien=lien_element("annonce", annonce.id),
    )


def communaute_de_l_ecran(session: Session, ecran: Ecran) -> CommunauteEcran:
    masques = _masques(session)
    return CommunauteEcran(
        sondage=_sondage(session, ecran, masques),
        idee=_idee(session, ecran, masques),
        annonce=_annonce(_annonce_a_la_une(session, ecran, masques)),
    )


def photo_d_annonce(
    session: Session, ecran: Ecran, annonce_id: int, rang: int
) -> Optional[tuple[Path, str]]:
    """La photo `rang` de l'annonce que l'écran met à la une — de nulle autre —, ou `None`."""
    annonce = _annonce_a_la_une(session, ecran, _masques(session))
    if annonce is None or annonce.id != annonce_id:
        return None
    return image_par_rang(_photos_annonce(annonce), rang)

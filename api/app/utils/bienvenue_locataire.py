"""Le message de bienvenue que le conseil publie pour un nouveau locataire (#3935).

## La demande (23/12/2026)

Sur le bloc d'un locataire (Espace CS › Baux), le conseil publie le message de l'annonce
d'arrivée — au fil, et au groupe WhatsApp s'il le coche. **Une fois par personne, jamais
deux** : « le bouton disparaît quand il a servi », et c'est le serveur qui retient.

## Une fois par PERSONNE

La personne est la clé du bloc (`locataire_du_bail.champs_du_locataire`) : un compte, ou
le même nom complet. `bienvenue_le` se pose sur tous ses baux en cours, et se lit sur tous
ses baux, terminés compris — un parking ajouté ensuite ne rouvre pas le geste. Trois
chemins mènent au même message, et chacun voit les deux autres :

- le conseil l'a déjà publié (`bienvenue_le`) ;
- le locataire a déjà publié sa propre annonce (`annonce_arrivee.annonce_existante`) ;
- le locataire s'inscrit APRÈS l'accueil du conseil : sa déclaration d'arrivée ne publie
  pas de seconde annonce (`accueilli_par_le_conseil`), que son bail lui soit déjà rattaché
  ou non — d'où la recherche par son nom complet aussi (et, si le conseil n'a pas saisi de
  prénom, par son nom de famille dans le même bâtiment).

Limites déclarées : deux homonymes sans compte sont une seule personne, comme à l'écran ;
supprimer le bail efface la mémoire de l'envoi.

## Plus après deux mois

Entrée depuis deux mois ou plus, une personne n'est plus une arrivante : le geste ne s'offre
plus (`arrivees_anciennes`, #3973, demandé le 23/12/2026). C'est la plus ancienne de ses entrées
CONNUES qui compte, tous baux confondus — un parking ajouté ensuite ne rouvre rien. Une
entrée que personne ne connaît (#3956) ne retire pas le geste. Le serveur refuse aussi
l'envoi : une app publiée peut encore montrer le bouton.

## L'auteur

Le locataire s'il a un compte — il lit et corrige sa propre présentation, comme pour
l'annonce d'arrivée ; sinon le membre du conseil qui publie.
"""

from __future__ import annotations

from typing import Iterable

from fastapi import HTTPException
from sqlmodel import Session, select

from app.auth.appartenance import est_locataire_du_bail
from app.models.copropriete import Lot
from app.models.core import LocationBail, StatutBail, Ticket, Utilisateur
from app.utils import horloge
from app.utils.annonce_arrivee import annonces_d_arrivee, publier
from app.utils.designation_lot import est_annexe
from app.utils.echeance_contrat import ajouter_mois
from app.utils.locataire_du_bail import champs_du_locataire, saisis_au_nom_de
from app.utils.mes_batiments import batiments_de_l_utilisateur
from app.utils.noms import cle_de_personne, nom_affiche
from app.utils.recuperer import precharger

#: Au-delà, le locataire n'est plus un nouvel arrivant.
MOIS_D_ACCUEIL = 2


def _baux_accueillis(session: Session) -> list[LocationBail]:
    """Les baux pour qui le conseil a publié le message."""
    return session.exec(
        select(LocationBail).where(LocationBail.bienvenue_le.is_not(None))  # type: ignore[union-attr]
    ).all()


def bienvenues_publiees(
    session: Session, baux: Iterable[LocationBail], cles: dict[int, str]
) -> dict[int, bool]:
    """Par bail : sa personne a-t-elle déjà son message ? Deux requêtes, quel que soit le nombre."""
    baux = list(baux)
    champs = champs_du_locataire(session, _baux_accueillis(session))
    accueillies = {c["locataire_cle"] for c in champs.values()}
    annonces = annonces_d_arrivee(session, {b.locataire_id for b in baux if b.locataire_id})
    return {b.id: cles[b.id] in accueillies or b.locataire_id in annonces for b in baux}


def arrivees_anciennes(session: Session, cles: dict[int, str]) -> dict[int, bool]:
    """Par bail : sa personne est-elle entrée depuis `MOIS_D_ACCUEIL` mois ou plus ?"""
    aujourd_hui = horloge.aujourd_hui()
    dates = session.exec(
        select(LocationBail).where(LocationBail.date_entree.is_not(None))  # type: ignore[union-attr]
    ).all()
    anciens = [b for b in dates if ajouter_mois(b.date_entree, MOIS_D_ACCUEIL) <= aujourd_hui]
    installees = {c["locataire_cle"] for c in champs_du_locataire(session, anciens).values()}
    return {bail_id: cle in installees for bail_id, cle in cles.items()}


def accueilli_par_le_conseil(session: Session, user: Utilisateur) -> bool:
    """Le conseil a-t-il déjà accueilli cette personne, à son compte ou à son nom ?"""
    accueillis = _baux_accueillis(session)
    if any(est_locataire_du_bail(b, user) for b in accueillis):
        return True
    #  Son bail ne lui est pas encore rattaché. Le rapprochement des noms admet le nom de
    #  famille seul : juste sur les lots d'une personne, il ferait ici d'un parent ou d'un
    #  homonyme la personne accueillie, et son annonce se tairait sans un mot. Il faut donc
    #  le même nom complet — ou, si le bail ne dit pas de prénom, le même bâtiment aussi.
    sans_compte = [
        b for b in accueillis if b.locataire_id is None and b.statut != StatutBail.termine
    ]
    nom = cle_de_personne(nom_affiche(user.prenom, user.nom))
    if any(
        cle_de_personne(nom_affiche(b.locataire_prenom, b.locataire_nom)) == nom
        for b in sans_compte
    ):
        return True
    sans_prenom = saisis_au_nom_de(user, [b for b in sans_compte if not b.locataire_prenom])
    lots = precharger(session, Lot, {b.lot_id for b in sans_prenom})
    return bool({lot.batiment_id for lot in lots} & batiments_de_l_utilisateur(user))


def _batiment(session: Session, baux: list[LocationBail]) -> int | None:
    """Le bâtiment du LOGEMENT de la personne — une cave ou une place n'en est pas un."""
    lots = precharger(session, Lot, {b.lot_id for b in baux})
    logements = sorted((lot for lot in lots if not est_annexe(lot)), key=lambda lot: lot.id)
    return next((lot.batiment_id for lot in logements if lot.batiment_id), None)


def accueillir(session: Session, bail: LocationBail, membre: Utilisateur) -> Ticket:
    """Publie le message de bienvenue du locataire de ce bail — 409 s'il l'a déjà.

    Les baux en cours sont VERROUILLÉS avant la question : deux membres du conseil qui
    cliquent ensemble publieraient deux messages. Ne committe pas.
    """
    en_cours = session.exec(
        select(LocationBail)
        .where(LocationBail.statut != StatutBail.termine)
        .order_by(LocationBail.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    if bail.id not in {b.id for b in en_cours}:
        raise HTTPException(409, "Ce bail est terminé : le message de bienvenue ne se publie plus.")
    champs = champs_du_locataire(session, en_cours)
    cle, nom = champs[bail.id]["locataire_cle"], champs[bail.id]["locataire_nom_affiche"]
    if not nom:
        raise HTTPException(
            409, "Renseignez le nom du locataire avant de publier son message de bienvenue."
        )
    if bienvenues_publiees(session, [bail], {bail.id: cle})[bail.id]:
        raise HTTPException(409, "Le message de bienvenue de ce locataire a déjà été publié.")
    if arrivees_anciennes(session, {bail.id: cle})[bail.id]:
        raise HTTPException(
            409,
            "Ce locataire est entré depuis deux mois ou plus : il n'est plus un nouvel arrivant.",
        )
    siens = [b for b in en_cours if champs[b.id]["locataire_cle"] == cle]
    annonce = publier(
        session,
        auteur_id=bail.locataire_id or membre.id,
        nom_complet=nom,
        batiment_id=_batiment(session, siens),
    )
    maintenant = horloge.maintenant()
    for b in siens:
        b.bienvenue_le = maintenant
        session.add(b)
    session.flush()
    return annonce


__all__ = ["accueilli_par_le_conseil", "accueillir", "arrivees_anciennes", "bienvenues_publiees"]

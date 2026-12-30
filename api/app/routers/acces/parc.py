"""Le **parc** de badges — ce que le conseil syndical voit, et ce qu'il en fait.

## Pourquoi ce module (14/09/2026, #953)

`resident.py` portait déjà les deux LECTURES du conseil syndical, et son en-tête
le disait : « les badges vus par leur porteur — et la vue d'ensemble du conseil
syndical ». Les gestes demandés — ajouter, corriger, retirer, exporter — l'ont
fait franchir les 500 lignes, et le plafond de modularité a désigné la couture
qui existait déjà.

🔴 **Deux lecteurs, deux questions.** Un résident demande *« quels sont MES
badges ? »* ; le conseil syndical demande *« qui a le badge 4521 ? »*. Ce n'est
pas la même requête, ce ne sont pas les mêmes droits, et ce ne sont pas les mêmes
gestes.

## Ce qui a changé le 14/09/2026 — et ce que cela renverse

L'écran était **délibérément en lecture seule** depuis le 06/09 (#805) : trois
routes d'écriture avaient été supprimées ce jour-là, au motif qu'enregistrer un
badge était déjà couvert deux fois — l'import en masse, et `declarer-badge` par
le résident.

Ce choix est **renversé, sur demande explicite** :

> « dans Espace CS / Badges & télécommandes : l'export, la suppression, l'ajout
>   ou la modification d'un vigik / télécommande n'est pas (encore) possible ⇒ à
>   mettre en priorité haute »

⚠️ Ce qui aurait été fautif n'était pas d'ouvrir l'écriture, c'était de la
**recopier**. Les gestes passent donc par le descripteur `utils/types_acces`
(v1.36.8), celui-là même dont l'absence avait laissé diverger le report du
`lot_id` entre vigik et télécommande.

🔒 **Les droits vivent dans `auth/deps`**, jamais ici : `require_cs_or_admin`
pour voir et corriger, `require_admin` pour supprimer définitivement.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlmodel import Session, select

from app.auth.deps import require_admin, require_cs_or_admin
from app.database import get_session
from app.models.core import (
    StatutAcces,
    Telecommande,
    Ticket,
    Utilisateur,
    Vigik,
)
from app.models.acces import COMMENTAIRE_MAX
from app.routers.acces.vues import AccesAdminOut, acces_admin_out
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.acces_choix import completer_objet, valider_acces
from app.utils.acces_passation import (
    confier_au_locataire,
    exiger_locataire_seul,
    reprendre_au_locataire,
)
from app.utils.acces_detachement import detacher_acces
from app.utils.acces_prestataire import corriger_detenteur, exiger_detenteur, verifier_exclusif
from app.utils.acces_personne_exterieure import (
    PersonneExterieureBody,
    corriger_personne,
    exiger_seule_main,
)
from app.utils.acces_gestes import (
    _acces_json,
    _prevenir_porteur,
    _tracer_sur_ticket,
    etat_avant,
    journaliser_acces,
    noter_si_modifie,
)
from app.utils.demandes_acces.stock import apres_mouvement
from app.utils.resolution_acces import exiger_code_libre, synchroniser_import
from app.utils.langue import langue_de_la_requete
from app.utils.types_acces import TELECOMMANDE, TYPES_ACCES, TypeAcces, VIGIK
from app.utils.recuperer import ou_404

router = APIRouter()


def type_acces_demande(type_cle: str) -> TypeAcces:
    """Le descripteur du type nommé dans l'URL, ou **422** — une seule écriture.

    ⚠️ Elle était recopiée dans chaque route à `{type_cle}` : une garde d'entrée
    recopiée se corrige à moitié, là où l'on regarde.

    Employée en `Depends`, elle rend le type **résolu** : la route reçoit un
    `TypeAcces`, pas une chaîne à valider. C'est la même forme que les
    dépendances d'autorisation de `auth/deps` — le contrôle est dans la
    signature, donc il ne peut pas être oublié dans le corps.

    🔴 Elle se déclare APRÈS la réservation : FastAPI résout les dépendances dans
    l'ordre de la signature, et son 422 répondait à un compte sans droit avant le
    403 (#3556, 🔒 `tests/test_externes_routes_reservees.py`).
    """
    type_acces = TYPES_ACCES.get(type_cle)
    if type_acces is None:
        raise HTTPException(422, f"Type invalide : {' ou '.join(TYPES_ACCES)}")
    return type_acces


class AccesAdminBody(CorpsRecu):
    """Ce que le conseil syndical saisit — à la création comme à la correction.

    ⚠️ **Tous les champs sont optionnels**, y compris à la création : c'est un
    `PATCH` partiel qui les réemploie. Le seul vraiment requis à la création est
    le `code`, et c'est le geste qui l'exige, pas le schéma — un schéma qui
    rendrait `code` obligatoire empêcherait de s'en servir pour la correction.
    """

    code: Optional[TexteCourt] = None
    #: Le copropriétaire pour qui l'accès est enregistré — le « saisi pour » des
    #: tickets, appliqué à un objet physique. `None` = ne pas changer ; `0` = personne de connu.
    porteur_id: Optional[int] = None
    #: Le bail dont le LOCATAIRE a l'objet en main, inscrit ou non (#3958) — exclusif du
    #: porteur. `None` = ne pas changer ; `0` = il ne l'a plus.
    bail_id: Optional[int] = None
    lot_id: Optional[int] = None
    #: Le prestataire qui le détient — le ménage, l'ascensoriste (18/12/2026) : sans lot
    #: ni porteur (`utils/acces_prestataire`). `None` = ne pas changer ; `0` = délier.
    prestataire_id: Optional[int] = None
    #: La personne extérieure qui l'a en main — l'infirmière, le proche, l'artisan (#3777) :
    #: le badge reste au lot. `None` = ne pas changer.
    personne_exterieure: Optional[PersonneExterieureBody] = None
    #: À la correction : `True` = la personne extérieure rend le badge, sa fiche s'efface.
    sans_personne_exterieure: bool = False
    #: 🔹 Ce que le badge ouvre. `None` = ne pas changer ; `[]` = « on ne sait pas ».
    perimetre_cible: Optional[list[str]] = None
    statut: Optional[StatutAcces] = None
    #: Le numéro du ticket auquel rattacher ce geste — saisi à la main,
    #: **vérifié** : un numéro inconnu refuse la saisie plutôt que d'enregistrer
    #: le badge sans le lien. Un rattachement silencieusement perdu est pire
    #: qu'une erreur affichée.
    ticket_numero: Optional[TexteCourt] = None
    #: Une exception décidée par le conseil : l'objet s'écarte exprès de la règle
    #: (`Vigik.exception_cs`). `None` = ne pas changer.
    exception_cs: Optional[bool] = None
    #: Ce que le conseil note sur l'objet. `None` = ne pas changer ; vide = effacer.
    commentaire: Optional[str] = Field(default=None, max_length=COMMENTAIRE_MAX)
    #: Ce que le conseil dit à l'occupant (`Vigik.note_occupant`) : même règle.
    note_occupant: Optional[str] = Field(default=None, max_length=COMMENTAIRE_MAX)


def _commentaire(texte: Optional[str]) -> Optional[str]:
    """Le commentaire ou la note à enregistrer — un texte vide l'efface."""
    return (texte or "").strip() or None


def _acces_admin(session: Session, type_acces: TypeAcces, objet_id: int):
    """L'objet vu par le conseil syndical — sans condition de propriété.

    🔒 Le pendant de `_acces_du_porteur`, et la différence est tout le sujet : le
    CS voit le parc ENTIER, un résident ne voit que le sien. Deux questions, deux
    fonctions — les fondre en une avec un drapeau `est_cs` ferait de ce drapeau
    la seule chose qui sépare « mes badges » de « tous les badges ».
    """
    objet = ou_404(session, type_acces.modele, objet_id, type_acces.libelle)
    return objet


def _ticket_par_numero(session: Session, numero: Optional[str]):
    """Le ticket dont le numéro a été saisi — ou l'erreur qui le dit.

    ⚠️ Un numéro inconnu **refuse** la saisie. L'alternative — enregistrer le
    badge et ignorer le lien — perdrait le rattachement sans que personne le
    sache, et c'est précisément ce que le ticket #953 demandait d'éviter en
    choisissant la saisie manuelle plutôt qu'un rapprochement deviné.
    """
    if not numero or not numero.strip():
        return None
    ticket = session.exec(select(Ticket).where(Ticket.numero == numero.strip())).first()
    if not ticket:
        raise HTTPException(422, f"Aucun ticket ne porte le numéro {numero.strip()}")
    return ticket


@router.post("/admin/{type_cle}", response_model=AccesAdminOut, status_code=201)
def creer_acces_admin(
    body: AccesAdminBody,
    user: Utilisateur = Depends(require_cs_or_admin),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le conseil syndical enregistre un accès POUR un copropriétaire.

    🔴 Troisième voie d'écriture, et elle est assumée (#953) : l'import en masse
    et `declarer-badge` ne couvrent pas le cas d'un badge remis en main propre
    par le conseil. Ce qui aurait été fautif, c'est de la RECOPIER — elle passe
    donc par le même descripteur que les deux autres.

    ⚠️ L'accès est **déduit** quand il n'est pas donné : le bâtiment du lot, ou
    celui des lots du porteur s'il n'y en a qu'un. La règle vit dans
    `utils/acces_perimetre`, et la migration 0190 en porte l'équivalent SQL.
    """
    code = (body.code or "").strip()
    if not code:
        raise HTTPException(422, "Code vide")
    #  Le badge appartient au lot (#1194) : un lot SUFFIT, un porteur aussi — ou, sans
    #  l'un ni l'autre, un prestataire (`utils/acces_prestataire`).
    exiger_detenteur(session, body.lot_id, body.porteur_id, body.prestataire_id)
    exiger_seule_main(body.personne_exterieure, body.porteur_id, body.prestataire_id)
    exiger_locataire_seul(
        body.bail_id, body.porteur_id, body.prestataire_id, body.personne_exterieure
    )
    porteur = ou_404(session, Utilisateur, body.porteur_id, "Porteur") if body.porteur_id else None
    exiger_code_libre(session, type_acces, code)

    ticket = _ticket_par_numero(session, body.ticket_numero)
    valider_acces(session, type_acces, body.perimetre_cible)

    objet = type_acces.modele(
        code=code,
        user_id=porteur.id if porteur else None,
        lot_id=body.lot_id,
        prestataire_id=body.prestataire_id or None,
        statut=body.statut or StatutAcces.actif,
        exception_cs=bool(body.exception_cs),
        commentaire=_commentaire(body.commentaire),
        note_occupant=_commentaire(body.note_occupant),
        perimetre_cible=_acces_json(
            session,
            type_acces,
            body.perimetre_cible,
            body.lot_id,
            porteur.id if porteur else None,
            body.statut or StatutAcces.actif,
            bool(body.exception_cs),
        ),
    )
    session.add(objet)
    session.flush()
    corriger_personne(session, objet, body.personne_exterieure, sans=False, auteur=user)
    bail = confier_au_locataire(session, type_acces, objet, body.bail_id, user)
    if bail and bail.locataire_id:
        porteur = session.get(Utilisateur, bail.locataire_id)
    journaliser_acces(user, type_acces, objet, None)  # une porte posée laisse sa trace
    synchroniser_import(session, type_acces, objet)  # le parc complète l'import
    apres_mouvement(session)
    session.commit()
    session.refresh(objet)

    _tracer_sur_ticket(session, ticket, user, type_acces, "enregistré")
    if porteur:
        _prevenir_porteur(session, porteur, type_acces, objet)
    return acces_admin_out([objet], session, type_acces, langue_de_la_requete(request), user)[0]


@router.patch("/admin/{type_cle}/{objet_id}", response_model=AccesAdminOut)
def modifier_acces_admin(
    objet_id: int,
    body: AccesAdminBody,
    user: Utilisateur = Depends(require_cs_or_admin),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Corriger un accès — tous ses champs, code compris (arbitré le 14/09/2026).

    ⚠️ Corriger le CODE revient presque toujours à désigner **un autre objet
    physique**. C'est accordé, et l'historique n'en dira rien : la ligne aura
    simplement changé. Si cela pose question un jour, le remède sera de tracer le
    changement de code, pas de retirer le geste.
    """
    objet = _acces_admin(session, type_acces, objet_id)
    avant, exception_avant, etat = objet.perimetre_cible, objet.exception_cs, etat_avant(objet)
    ticket = _ticket_par_numero(session, body.ticket_numero)
    #  🔒 La MÊME validation qu'à la création, et c'est tout l'intérêt de la
    #  sortir du formulaire : une restriction qui ne vivrait que dans l'écran
    #  laisserait la correction ouverte à ce que la création refuse.
    valider_acces(session, type_acces, body.perimetre_cible)
    exiger_locataire_seul(
        body.bail_id, body.porteur_id, body.prestataire_id, body.personne_exterieure
    )
    reprendre_au_locataire(session, type_acces, objet, body.bail_id, user)
    #  Avant le lot et le porteur : désigner un prestataire détache l'objet de son lot.
    corriger_detenteur(session, objet, body.lot_id, body.porteur_id, body.prestataire_id)
    exiger_seule_main(body.personne_exterieure, body.porteur_id, body.prestataire_id)

    if body.code is not None:
        code = body.code.strip()
        if not code:
            raise HTTPException(422, "Code vide")
        exiger_code_libre(session, type_acces, code, sauf_id=objet.id)
        objet.code = code
    if body.porteur_id is not None:
        if body.porteur_id:
            ou_404(session, Utilisateur, body.porteur_id, "Porteur")
        objet.user_id = body.porteur_id or None
    if body.lot_id is not None:
        objet.lot_id = body.lot_id or None
    if body.statut is not None:
        objet.statut = body.statut
    verifier_exclusif(objet)
    corriger_personne(session, objet, body.personne_exterieure, body.sans_personne_exterieure, user)
    confier_au_locataire(session, type_acces, objet, body.bail_id, user)
    if body.exception_cs is not None:
        objet.exception_cs = body.exception_cs
    if body.commentaire is not None:
        objet.commentaire = _commentaire(body.commentaire)
    if body.note_occupant is not None:
        objet.note_occupant = _commentaire(body.note_occupant)
    if body.perimetre_cible is not None:
        objet.perimetre_cible = _acces_json(
            session, type_acces, body.perimetre_cible, None, None, exception=objet.exception_cs
        )
    #  Après TOUS les champs : un badge qui redevient actif reçoit ses accès fixes — sauf
    #  l'exception décidée par le conseil, qui garde ce qu'il a enregistré.
    completer_objet(session, type_acces, objet)
    journaliser_acces(user, type_acces, objet, avant, exception_avant)
    noter_si_modifie(objet, etat, user)
    session.add(objet)
    synchroniser_import(session, type_acces, objet)  # le parc complète l'import
    apres_mouvement(session)
    session.commit()
    session.refresh(objet)
    _tracer_sur_ticket(session, ticket, user, type_acces, "corrigé")
    return acces_admin_out([objet], session, type_acces, langue_de_la_requete(request), user)[0]


@router.delete("/admin/{type_cle}/{objet_id}", status_code=204)
def supprimer_acces_admin(
    objet_id: int,
    user: Utilisateur = Depends(require_admin),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
):
    """🔒 Suppression DÉFINITIVE — administrateur seulement (arbitré le 14/09/2026).

    Le conseil syndical, lui, passe un badge en « perdu » ou « suspendu » par le
    `PATCH` ci-dessus. La distinction n'est pas administrative, elle est
    factuelle : **un badge perdu a existé**, et le parc doit pouvoir dire qu'il
    circule dans la nature. Une ligne saisie par erreur, elle, n'a jamais existé.
    Les confondre ferait disparaître des badges réels.

    C'est la règle déjà déployée partout — archiver sur la vue principale,
    supprimer réservé à l'admin (`ux-patterns` §8).
    """
    _acces_admin(session, type_acces, objet_id)
    detacher_acces(session, objet_id, type_acces.modele_import, type_acces.colonne_import)
    session.delete(session.get(type_acces.modele, objet_id))
    apres_mouvement(session)
    session.commit()


#  ⚠️ Les deux seules routes du parc qui ne sont PAS paramétrées par
#  `{type_cle}`, et c'est délibéré : un `{type_cle}` avalerait les listes
#  d'import des deux autres modules. Le pourquoi est dans `__init__` —
#  « Ordre de montage », qui porte déjà cette contrainte.
@router.get("/admin/vigiks", response_model=list[AccesAdminOut])
def list_vigiks(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Tous les badges Vigik de la copropriété, avec leur porteur."""
    vigiks = session.exec(select(Vigik)).all()
    return acces_admin_out(vigiks, session, VIGIK, langue_de_la_requete(request), user)


@router.get("/admin/telecommandes", response_model=list[AccesAdminOut])
def list_telecommandes(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Toutes les télécommandes de parking, avec leur porteur."""
    objets = session.exec(select(Telecommande)).all()
    return acces_admin_out(objets, session, TELECOMMANDE, langue_de_la_requete(request), user)


#  🔴 TROIS ROUTES D'ÉCRITURE SUPPRIMÉES ICI le 06/09/2026 (#805), sur arbitrage :
#
#      PATCH  /acces/admin/vigiks/{id}      (changer le statut)
#      POST   /acces/admin/vigiks           (créer un badge)
#      POST   /acces/admin/telecommandes    (créer une télécommande)
#
#  Aucune n'avait d'appelant, et surtout : le besoin qu'elles servaient est déjà
#  couvert DEUX fois.
#
#  | Enregistrer des badges | par où |
#  |---|---|
#  | en masse | l'import Excel + `resoudre_import_*` |
#  | à l'unité | `POST /acces/declarer-badge`, par le résident lui-même |
#
#  Une troisième voie de création, jamais exercée, est du code qui dérive sans
#  qu'on le voie : `changer-role` était dans cet état et avait accumulé un
#  passe-droit que les gestes vivants n'ont pas (#801, même journée).
#
#  ⚠️ Elles n'étaient PAS défectueuses — vérifié : `create_vigik` appelait bien
#  `_create_user_vigiks`, comme la résolution d'import. C'est leur redondance qui
#  les condamne, pas un défaut. Les retirer sur un défaut supposé aurait été un
#  mauvais motif pour une bonne décision.
#
#  Ce qui RESTE, et pourquoi : les deux LECTURES ci-dessus répondent à une
#  question qu'aucun autre écran ne sait poser — « quels badges circulent, et
#  chez qui ? ». C'est le seul trou réel qu'avait ce domaine.


#  📤 L'EXPORT du parc (CSV puis classeur Excel) vit dans `parc_export` depuis le 22/12/2026
#  (#3903) : il gagnait un format, un tri et une colonne, et ce fichier touchait les 500 lignes.

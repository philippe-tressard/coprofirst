from collections.abc import Iterable
from typing import TypeVar

from fastapi import Depends, HTTPException, Cookie, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.auth.jetons_appareil import JetonLu, jeton_lu, noter_lecture, route_ouverte
from app.auth.jetons_rafraichissement import session_encore_ouverte
from app.auth.jwt import decode_token, empreinte_du_compte
from app.auth.mot_de_passe_a_changer import chemin_demande, exiger_mot_de_passe_change
from app.database import get_session
from app.utils import horloge
from app.utils.nature_affaire import est_actualite
from app.utils.recuperer import ou_404
from app.utils.valeurs import valeur
from app.models.core import (
    Notification,
    RoleUtilisateur,
    Utilisateur,
)
from app.models.ecrans import Ecran
from app.auth.operateur import est_operateur


def _get_current_user(
    access_token: str | None = Cookie(default=None),
    session: Session = Depends(get_session),
) -> Utilisateur:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non authentifié")

    payload = decode_token(access_token)
    if payload is None or payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide")

    user_id: int = payload.get("sub")
    user = session.get(Utilisateur, int(user_id))
    if not user or not user.actif:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable ou inactif"
        )

    #  🔴 Le jeton d'accès est AUTOPORTEUR : sans ces deux questions, rien ne l'invalide
    #  avant 120 minutes. L'EMPREINTE du compte (#1063) tombe pour toutes ses sessions
    #  avec un mot de passe changé ou un rejeu (`generation_sessions`, #2481) ; gratuite,
    #  le compte est chargé. Absente : refus, sinon un émetteur l'oublierait en silence.
    #  La SESSION (`sid`) tombe seule, à la déconnexion (23/11/2026) — une lecture
    #  indexée. Un jeton d'avant n'en porte pas : jugé sur l'empreinte, il expire seul.
    sid = payload.get("sid")
    if payload.get("pwd") != empreinte_du_compte(
        user.hashed_password, user.generation_sessions
    ) or (sid is not None and not (isinstance(sid, str) and session_encore_ouverte(session, sid))):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidée — reconnectez-vous.",
        )
    return user


def get_current_user(
    request: Request, user: Utilisateur = Depends(_get_current_user)
) -> Utilisateur:
    #  Un mot de passe temporaire ne sert qu'à en changer (#3019) : la règle vit à côté.
    return exiger_mot_de_passe_change(user, request)


#: Le jeton d'un APPAREIL appairé — montre, écran de hall (#2770, #2771) —, présenté en
#: `Authorization: Bearer`. Déclaré au contrat comme schéma de sécurité `JetonAppareil` ;
#: `auto_error=False` : son absence se refuse ici, par le même 401 que le reste.
_JETON_APPAREIL = HTTPBearer(
    auto_error=False,
    scheme_name="JetonAppareil",
    description="Le jeton d'un appareil appairé (montre, écran de hall, TV) : une portée, "
    "et seulement les routes qu'elle ouvre.",
)


def _appareil_autorise(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None,
    session: Session,
) -> JetonLu:
    """🔴 LA porte des jetons d'appareil : la seule fonction qui en accepte un.

    Jeton absent, inconnu, échu, retiré, ou sujet qui ne doit plus rien ouvrir → 401.
    Jeton valide sur une route que sa portée n'ouvre pas → 403 : la table
    (`auth/jetons_appareil.PORTEES`) est relue à chaque requête, sur le chemin demandé,
    défaut fermé. La dernière lecture n'est notée qu'après.
    🔒 `test_jetons_appareil.py` (toutes les routes, chaque portée).
    """
    maintenant = horloge.maintenant()
    lu = jeton_lu(session, identifiants.credentials, maintenant) if identifiants else None
    if lu is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non authentifié")
    if not route_ouverte(lu.portee, request.method, chemin_demande(request)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Hors de la portée de cet appareil"
        )
    noter_lecture(session, lu, maintenant)
    return lu


#: La sorte de sujet qu'attend une dépendance d'appareil : un compte, ou un écran.
T = TypeVar("T", Utilisateur, Ecran)


def _sujet_de_l_appareil(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None,
    session: Session,
    attendu: type[T],
) -> T:
    """Le sujet du jeton d'appareil, s'il est de la sorte qu'attend la dépendance — un
    compte ou un écran ; sinon 403 : défaut fermé, si la table s'égarait."""
    sujet = _appareil_autorise(request, identifiants, session).sujet
    if not isinstance(sujet, attendu):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Hors de la portée de cet appareil"
        )
    return sujet


def lecteur_du_compte(
    request: Request,
    access_token: str | None = Cookie(default=None),
    identifiants: HTTPAuthorizationCredentials | None = Depends(_JETON_APPAREIL),
    session: Session = Depends(get_session),
) -> Utilisateur:
    """La session par cookie, ou le jeton d'un appareil dont le SUJET est un compte — la
    montre (#2771) ou la TV (#3182) —, pour une route de lecture qu'une portée ouvre.

    Un cookie présent l'emporte et se juge comme partout (`_get_current_user`). Sinon le
    jeton passe par `_appareil_autorise`, qui relit la table des portées sur le chemin
    demandé : la route rend alors à l'appareil exactement ce qu'elle rend à la session du
    même compte. Une route ne la prend que si une portée l'ouvre (🔒 `test_jetons_appareil`,
    les deux sens du câblage).
    """
    if access_token:
        return exiger_mot_de_passe_change(_get_current_user(access_token, session), request)
    return _sujet_de_l_appareil(request, identifiants, session, Utilisateur)


def ecran_appaire(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None = Depends(_JETON_APPAREIL),
    session: Session = Depends(get_session),
) -> Ecran:
    """L'écran de hall qui présente son jeton (#2770) — aucune personne derrière lui.

    Aucune session par cookie ici : un écran n'a pas de compte, et une personne connectée
    lit les affiches par l'Espace CS, avec ce qu'il montre de plus.
    """
    return _sujet_de_l_appareil(request, identifiants, session, Ecran)


def utilisateur_ou_anonyme(
    request: Request,
    access_token: str | None = Cookie(default=None),
    identifiants: HTTPAuthorizationCredentials | None = Depends(_JETON_APPAREIL),
    session: Session = Depends(get_session),
) -> Utilisateur | None:
    """Le compte de la session, celui d'un appareil appairé, ou `None` pour un visiteur.

    Pour une route publique qui RATTACHE ce qu'elle reçoit au compte s'il y en a
    un (la mesure d'audience). Même chaîne que `get_current_user` — `actif`,
    empreinte du mot de passe — : un second lecteur du cookie ne suivrait pas
    ses durcissements (#1595). Un cookie présent l'emporte, et ne fait jamais refuser :
    `sendBeacon` ne lit pas la réponse.

    Sans cookie, un jeton d'appareil présenté (la TV d'un compte, la montre, #3195) passe
    par la porte unique `_appareil_autorise`, comme pour `lecteur_du_compte` : la route doit
    être dans sa portée, et son sujet un compte — un écran de hall n'a personne derrière
    lui, il est refusé (403) plutôt que compté en visiteur. Un jeton inconnu ou échu : 401,
    que l'app lit. Sans l'un ni l'autre : le visiteur anonyme.
    """
    if access_token:
        try:
            return _get_current_user(access_token, session)
        except HTTPException:
            return None
    if identifiants is None:
        return None
    return _sujet_de_l_appareil(request, identifiants, session, Utilisateur)


#  🔴 `get_acting_user` A ÉTÉ RETIRÉE le 02/10/2026 (#1534). Elle lisait
#  l'en-tête `X-Acting-As` que le front posait pour « Agir pour… », et AUCUNE
#  route ne l'a jamais prise : l'aidant écrivait sous sa propre identité
#  pendant que l'écran disait « Vous agissez pour ». Arbitré : la délégation
#  est en LECTURE SEULE — l'aidant lit ce que lit la personne qu'il aide, par
#  `utils/delegations_actives` (#1303), sans en-tête ni commutateur.
#  L'action déléguée pourra revenir comme fonctionnalité : elle devra alors
#  dire QUELS gestes elle couvre, et être prise par leurs routes —
#  `test_autorisation.py` refuse une dépendance qu'aucune route ne prend.
#
#  `require_role`, fabrique qu'aucune route n'a jamais appelée, est partie le
#  même jour pour la même raison : une règle d'accès qui ne s'applique nulle
#  part n'est qu'une promesse.


def est_proprietaire_ou_conseil(user: Utilisateur) -> bool:
    """Copropriétaire, conseil syndical ou administration — le PRÉDICAT que
    `require_proprietaire` refuse. Le fil d'activité le demande sans lever
    (une question au règlement, 11/10/2026) : la règle s'appelle, ne se recopie pas."""
    return user.has_role(
        RoleUtilisateur.propriétaire, RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin
    )


def require_proprietaire(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
    if not est_proprietaire_ou_conseil(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Réservé aux propriétaires"
        )
    return user


def exiger_moderateur(user: Utilisateur, motif: str = "Réservé au conseil syndical et à l'admin"):
    """Le REFUS « réservé au conseil » (403), sur le PRÉDICAT — jamais redérivé : deux
    écritures de « qui modère » divergeraient en silence (#1028). `motif` ne dit que le
    geste refusé ; quatre copies hors d'`auth/` l'écrivaient (#2942)."""
    if not est_moderateur(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=motif)


def require_cs_or_admin(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
    exiger_moderateur(user)
    return user


def require_admin(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
    if not user.has_role(RoleUtilisateur.admin):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Réservé à l'admin")
    return user


def require_operateur(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
    if not est_operateur(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Réservé à l'opérateur de la plateforme"
        )
    return user


def peut_poser_questions_reglement(user: Utilisateur, session: Session) -> bool:
    """Ce copropriétaire, ce membre du conseil, peut-il interroger le règlement ?

    Le conseil syndical et l'administration, toujours ; les copropriétaires, si
    l'administration leur a ouvert l'usage (Admin › Assistant IA, case décochée
    par défaut). Le PRÉDICAT : l'onglet le demande pour se montrer
    (`GET /reglement/acces`), la dépendance ci-dessous pour refuser. Il ne juge
    pas le rôle de copropriétaire : la dépendance l'exige avant lui.
    """
    from app.utils.question_reglement.production import ouvert_aux_coproprietaires

    return est_moderateur(user) or ouvert_aux_coproprietaires(session)


def require_questions_reglement(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
) -> Utilisateur:
    """Les questions au règlement de copropriété (Ma résidence › Règlement, 11/10/2026).

    Les copropriétaires — occupants ou bailleurs —, le conseil syndical et
    l'administration : la règle du carnet d'entretien (`require_proprietaire`),
    qui laisse dehors locataires, mandataires, aidants et syndic ; puis
    `peut_poser_questions_reglement`, qui ne laisse entrer les copropriétaires
    que si l'usage leur est ouvert.
    """
    if not peut_poser_questions_reglement(user, session):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Les questions au règlement sont réservées au conseil syndical pour le moment.",
        )
    return user


def question_reglement_visible(question, user: Utilisateur, session: Session) -> bool:
    """Ce lecteur voit-il cette question au règlement ? — l'onglet et le fil d'activité.

    Il faut d'abord passer la porte de l'onglet (`require_questions_reglement` :
    copropriétaire ou conseil, usage ouvert aux copropriétaires), puis être son
    AUTEUR, ou modérer : une question dit souvent ce qu'on envisage chez soi.
    L'administration refermant l'usage, les questions d'un copropriétaire quittent
    aussi son fil (arbitré le 11/10/2026 : « les mêmes droits de visibilité »).
    """
    return (
        est_proprietaire_ou_conseil(user)
        and peut_poser_questions_reglement(user, session)
        and (est_moderateur(user) or est_auteur(question, user))
    )


def est_moderateur(user: Utilisateur) -> bool:
    """Cet utilisateur MODÈRE-t-il — conseil syndical, ou administration ?

    C'est LA définition, et la seule. Le conseil syndical et l'administration
    voient plus, corrigent plus et font avancer ce qu'ils n'ont pas écrit : c'est
    la même notion partout — visibilité d'un document réservé, message interne
    d'un ticket, champs de commandement, catégories, flux de santé.

    POURQUOI ICI (16/08/2026, élargi le 20/09). La règle était écrite en ligne,
    une fois par champ — `destinataire_syndic if est_cs else False`, répété cinq
    fois. Elle a été ramenée ici, et c'était la bonne place ; mais sous le nom
    `peut_commander`, qui décrivait **un geste** au lieu du rôle. Un nom qui parle
    d'un usage n'est appelé que par cet usage : les vingt-cinq autres endroits ont
    continué de redériver `has_role(conseil_syndical, admin)` en ligne, sans voir
    qu'ils posaient la même question (#1028). Renommé, pas aliasé — un alias
    laisserait croire à deux notions (`standards/02` §1.6).

    C'est un PRÉDICAT, pas une dépendance FastAPI : il DIT, il ne refuse pas.
    `require_cs_or_admin` est l'autre geste — il lève un 403 — et il s'appuie sur
    celui-ci. Refuser n'est pas toujours juste : un résident a le droit de créer
    un ticket, simplement pas d'en fixer l'adressage ni l'étape.

    🔒 `api/tests/test_moderateur_source_unique.py` refuse toute redérivation en
    ligne — un appel ou deux joints par `or` (#2940) —, lit l'arbre syntaxique, et
    vérifie que ce prédicat existe encore —
    un contrôle qui ne trouve plus sa source passerait au vert sans rien mesurer.
    """
    return user.has_role(RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin)


#  ── Qui peut ÉDITER, qui peut COMMENTER ─────────────────────────────────────
#
#  🔴 Deux droits distincts, arbitrés par l'utilisateur le 18/08/2026 :
#
#    > « Seul l'auteur peut l'éditer ou le commenter, avec l'admin (en cas de
#    >   Pb), mais aussi le CS peut commenter, pas éditer (s'il est au courant de
#    >   certaines choses et influer sur le workflow ou émettre un commentaire) »
#
#  Le conseil syndical sait des choses et doit pouvoir peser sur le suivi ;
#  réécrire le ticket d'un résident n'est pas son rôle. C'était pourtant le cas :
#  `update_ticket` acceptait tout membre du CS sur n'importe quel ticket.
#
#  ⚠️ Ces fonctions vivent ICI et nulle part ailleurs. L'audit du 26/07/2026 a
#  trouvé trois dérives installées sans que rien ne les signale, dont un doublon
#  de `require_proprietaire` écrit dans un routeur et documenté comme officiel
#  dans les specs — la spec légitimait la dérive au lieu de la signaler.
#
#  Elles sont PURES (pas de `Depends`) : l'objet n'est connu qu'après lecture en
#  base, une dépendance FastAPI ne peut donc pas trancher. C'est aussi ce qui les
#  rend vérifiables sans monter d'application.


def est_rattache_au_lot(
    user: Utilisateur, lot_id: int, *, comme: Iterable[str] | None = None
) -> bool:
    """Ce lot est-il rattaché à cet utilisateur par une association ACTIVE ?

    `comme` restreint la NATURE du lien (`TypeLien`, en valeurs) : « rattaché
    comme copropriétaire » n'est pas « rattaché ». Donner un lot à bail l'exige
    (#1535) — le locataire d'un lot n'en est pas le bailleur. Sans lui, tout lien
    actif répond oui, ce que veulent l'étage du lot et la commande d'un badge.
    Un paramètre et non une seconde fonction : deux écritures de la question
    divergeraient sur `actif`, et c'est exactement le défaut de #1028.

    🔴 La question était écrite **deux fois** avant le 19/09/2026 (#1028), et les
    deux écritures divergeaient sur le cas qui compte : `routers/lots.py` exigeait
    le lien actif, `routers/acces/resident.py::creer_commande` non. Un ancien
    occupant, dont le rattachement avait été désactivé, pouvait donc encore
    commander un badge Vigik ou une télécommande pour ce lot.

    Le refus existait à dix lignes de là, dans un autre fichier. C'est la forme
    ordinaire de ce défaut : **un accès donné à trop de monde ne fait aucun
    bruit** — personne ne se plaint de pouvoir faire quelque chose, et on ne
    l'apprend que le jour où quelqu'un s'en sert.

    ⚠️ `actif` n'est pas un détail de mise en œuvre : c'est **la** règle. Un
    `UserLot` désactivé est l'historique d'un rattachement, pas un rattachement.
    `api/tests/test_appartenance_lot_source_unique.py` refuse qu'une décision
    d'accès relise `UserLot` pour son propre compte, **et** que cette fonction-ci
    cesse de regarder `actif` — une source unique relâchée ne protège plus rien,
    elle garantit seulement que tout le monde se trompe au même endroit.

    C'est un PRÉDICAT, comme `est_moderateur` : il dit, il ne refuse pas.
    L'appelant choisit son code d'erreur, parce que 403 et 404 ne disent pas la
    même chose de ce que le demandeur a le droit de savoir.
    """
    natures = None if comme is None else set(comme)
    return any(
        ul.lot_id == lot_id and ul.actif and (natures is None or valeur(ul.type_lien) in natures)
        for ul in user.user_lots
    )


def est_auteur(objet, user: Utilisateur) -> bool:
    """L'objet est-il *celui de* cet utilisateur ?

    🔴 PUBLIQUE depuis le 29/08/2026. Elle s'appelait `_est_concerne` et n'était
    lue que par les deux fonctions ci-dessous — pendant que QUATORZE sites
    réécrivaient `objet.auteur_id != user.id` à la main, avec CINQ définitions
    différentes de « ou quelqu'un de plus haut ». Une règle d'accès privée n'est
    pas centralisée : elle est seulement inaccessible.

    ⚠️ « Saisi pour » compte comme auteur, et c'est la raison d'être du champ :
    un membre du CS qui dépose un ticket **au nom d'un résident** ne le dépossède
    pas de sa demande. Sans cela, le résident concerné serait le seul à ne pas
    pouvoir corriger ce qui parle de lui.
    """
    uid = user.id
    #  ⚠️ Sans identifiant, on ne compare rien : `None == None` rendrait VRAI sur
    #  tout objet dont l'auteur est nul, et ouvrirait l'édition à qui n'a pas
    #  d'identité. Un utilisateur authentifié en a toujours un — c'est donc une
    #  garde défensive. (Son jumeau du front a disparu : les écrans lisent les
    #  droits que l'API leur sert.)
    if uid is None:
        return False
    return (
        getattr(objet, "auteur_id", None) == uid
        or getattr(objet, "saisi_pour_user_id", None) == uid
    )


def peut_editer(objet, user: Utilisateur) -> bool:
    """Corriger le CONTENU : titre, description, pièces, périmètre…

    L'auteur (ou le « saisi pour »), et l'admin en cas de problème. **Pas le
    conseil syndical** : il agit sur le suivi, il ne réécrit pas la demande.

    ⚠️ Une ACTUALITÉ (#1091) : c'est une information du conseil, et le conseil
    la corrige — comme il corrigeait l'ancienne publication, quel qu'en soit
    l'auteur. Son auteur aussi : l'arrivant corrige sa propre annonce de
    bienvenue (#821), sans décider pour autant qui la lit (`correction.py`).
    La règle vit ici, avec l'autre, et non dans un routeur.
    """
    if est_actualite(objet):
        return est_moderateur(user) or est_auteur(objet, user)
    return est_auteur(objet, user) or user.has_role(RoleUtilisateur.admin)


def exiger_non_externe(user: Utilisateur, geste: str) -> None:
    """Un compte EXTERNE ne contribue pas — il consulte (lève 403 sinon).

    ## Pourquoi cette fonction existe (06/09/2026)

    Cette condition était écrite **cinq fois**, mot pour mot :

    | Fichier | Geste refusé |
    |---|---|
    | `routers/idees.py` | soumettre une idée |
    | `routers/idees.py` | voter pour une idée |
    | `routers/reponses_communaute.py` | répondre |
    | `routers/sondages/participation.py` | voter à un sondage |
    | `routers/tickets/crud.py` | ouvrir un ticket |

    🔴 **Une règle d'autorisation en cinq exemplaires se durcit une fois sur
    cinq.** C'est exactement ce qui était arrivé aux destinataires d'e-mail
    (`utils/destinataires.py`, quatre copies jusqu'au 31/08) et à
    `_require_bailleur`, doublon de `require_proprietaire` posé hors du module
    central avec dix-sept endpoints dessus — que la spec documentait comme
    officiel. Ici, le jour où un sixième rôle devra être écarté, ou où la
    dérogation du conseil syndical devra tomber, il y aura **un** endroit.

    ⚠️ Le CS et l'admin gardent la main **même externes** : c'est la dérogation
    que portaient les cinq copies, et elle n'est pas anodine — un conseiller
    syndical qui n'habite plus la résidence reste conseiller.

    `geste` complète le message lu par l'utilisateur (« … ne peuvent pas
    <geste> ») : c'est la seule chose qui variait entre les cinq.
    """
    if user.has_role(RoleUtilisateur.externe) and not est_moderateur(user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Les utilisateurs externes ne peuvent pas {geste}",
        )


def peut_commenter(objet, user: Utilisateur) -> bool:
    """Ajouter une entrée d'Historique, et faire avancer le workflow.

    Les mêmes, **plus le conseil syndical** — c'est lui qui suit les dossiers.
    """
    return peut_editer(objet, user) or user.has_role(RoleUtilisateur.conseil_syndical)


def lit_les_notes_internes(user: Utilisateur) -> bool:
    """Les messages `interne` d'une affaire : le conseil syndical et l'admin."""
    return est_moderateur(user)


def ma_notification(
    notif_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
) -> Notification:
    """La notification demandée, **si elle est adressée à celui qui la demande**.

    ## Pourquoi elle est ici (18/09/2026)

    « Une notification n'appartient qu'à son destinataire » s'écrivait **quatre
    fois** : deux fois dans `routers/notifications.py`, et deux fois de plus dans
    `routers/admin/communications.py` — qui doublait purement et simplement ces
    routes, sous un préfixe `/admin` qui laissait croire à autre chose.

    ⚠️ Ces deux routes-là étaient déclarées « sans consommateur front » avec pour
    raison « API d'administration exposée pour l'exploitation ». C'était faux :
    elles rendaient les notifications de l'utilisateur CONNECTÉ, exactement ce
    que `/notifications` donne déjà. Une exception dont la raison est fausse est
    pire qu'absente — elle ferme la question.

    ⚠️ Répond **404** et non 403 : un 403 confirmerait l'existence d'une
    notification qu'on n'a pas le droit de voir. C'est le choix qu'avaient déjà
    fait les quatre copies, et il se garde.
    """
    return ou_404(
        session, Notification, notif_id, "Notification", sous={"destinataire_id": user.id}
    )


def mes_notifications(user: Utilisateur):
    """La condition SQL « adressée à cet utilisateur » — celle des gestes sur PLUSIEURS
    notifications (la liste, tout marquer lu, supprimer les lues ou une sélection, #2535).

    Le pendant groupé de `ma_notification` : un identifiant d'autrui glissé dans une
    sélection ne passe pas ce filtre, il est ignoré — jamais supprimé, jamais compté.
    """
    return Notification.destinataire_id == user.id

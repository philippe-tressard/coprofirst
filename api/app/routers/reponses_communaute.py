"""Les réponses d'une rubrique de communauté — UNE écriture, deux rubriques.

## Le défaut (05/09/2026, relevé par comparaison des corps de fonctions)

`annonces.py` et `idees.py` portaient chacun **trois** routes de réponses —
lister, créer, supprimer — mesurées identiques à **99 %**, **94 %** et **99 %**.
Six fonctions pour deux fois la même chose. Ne variaient que :

* le modèle de la cible (`PetiteAnnonce` / `Idee`) ;
* le mot dans les messages (« Annonce introuvable » / « Idée introuvable ») ;
* le libellé de notification (« votre annonce » / « votre idée ») ;
* le préfixe du lien (`annonce` / `idee`) et le discriminant `rubrique`.

C'est-à-dire **rien qui tienne à la logique**, et tout ce qui tient au sujet.

🔴 Une règle recopiée ne se durcit pas : celle qui compte ici est
`if user.has_role(externe) and not has_role(cs, admin)` — le refus opposé aux
comptes externes. Écrite deux fois, elle se corrige une fois sur deux. C'est
exactement ce qui était arrivé aux destinataires d'e-mail, en quatre exemplaires
(`utils/destinataires.py`).

## Ce que ce module est

Une **fabrique de routes** : `enregistrer_routes_reponses()` pose les trois
routes sur le routeur qu'on lui donne, adaptées par ses paramètres. L'objet est
donc enrichi et adapté, pas recopié — un troisième sujet de communauté
n'écrirait pas une ligne de logique, seulement sa déclaration.

⚠️ **Le nom du paramètre de chemin devient `cible_id`** partout. Il n'apparaît
pas dans l'URL appelée (`/annonces/12/reponses` est inchangée) : il ne se voyait
que dans le schéma OpenAPI, lui-même fermé en production.

⚠️ Ce module ne porte PAS l'affichage d'une réponse (`enrich_reponse`,
`tri_reponses`, `auteur_meta`) : ces fonctions vivaient déjà dans
`utils/communaute.py`, partagées. On ne déplace que ce qui était en double.
"""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.auth.deps import exiger_non_externe, get_current_user, peut_commenter
from app.database import get_session
from app.models.core import Batiment, ReponseCommunaute, Utilisateur
from app.schemas_communaute import ReponseCommunauteRead
from app.utils.masquage import auteurs_masques, garder
from app.utils.langue import LANGUE_PAR_DEFAUT, langue_de_la_requete
from app.utils.communaute import exiger_acces
from app.utils.recuperer import ou_404, precharger
from app.utils.reponses import (
    auteur_meta,
    enrich_reponse,
    notifier_nouvelle_reponse,
    tri_reponses,
)
from app.utils.liens import lien_element
from app.auth.appartenance import exiger_cible_visible


class ReponseCreate(BaseModel):
    """Le corps d'une réponse — écrit deux fois jusqu'au 05/09/2026.

    `annonces.py` et `idees.py` le déclaraient chacun, à l'identique. Un schéma
    d'entrée recopié est une validation qui se durcit d'un seul côté.
    """

    contenu: str


class ReponseCommunauteCreeeRead(ReponseCommunauteRead):
    """La réponse qu'on vient de publier sur une idée ou une annonce : plus sa cible."""

    cible_id: int


def reponses_de(
    rubrique: str,
    cible_id: int,
    session: Session,
    *,
    lecteur: Utilisateur,
    langue: str = LANGUE_PAR_DEFAUT,
) -> list[dict]:
    """Les réponses d'une cible, telles que `lecteur` les lit : CS/admin en tête
    (plus de poids), puis chronologique.

    Écrite une fois : `annonces` et `idees` en avaient chacune leur copie, sous
    le même nom `_reponses_for`, à la rubrique près.
    """
    return reponses_des_cibles(rubrique, [cible_id], session, lecteur=lecteur, langue=langue)[
        cible_id
    ]


def reponses_des_cibles(
    rubrique: str,
    cible_ids: list[int],
    session: Session,
    *,
    lecteur: Utilisateur,
    langue: str = LANGUE_PAR_DEFAUT,
) -> dict[int, list[dict]]:
    """Les réponses de CHAQUE cible d'une liste, comme `reponses_de` les rend — lues d'une
    requête, le masquage du lecteur relu une fois, auteurs et bâtiments préchargés (#3431).
    Une cible sans réponse a sa liste vide."""
    par_cible: dict[int, list[dict]] = {i: [] for i in cible_ids}
    if not cible_ids:
        return par_cible
    reps = session.exec(
        select(ReponseCommunaute).where(
            ReponseCommunaute.rubrique == rubrique,
            col(ReponseCommunaute.cible_id).in_(cible_ids),
        )
    ).all()
    #  Sans les réponses de qui ce lecteur a masqué (#2861).
    reps = garder(reps, auteurs_masques(session, lecteur))
    #  `enrich_reponse` lit l'auteur et son bâtiment par `session.get` : chargés ici,
    #  d'une requête chacun, ils ne coûtent plus rien (garder les listes vivantes).
    auteurs = precharger(session, Utilisateur, {r.auteur_id for r in reps})
    _batiments = precharger(session, Batiment, {u.batiment_id for u in auteurs})
    for r in reps:
        par_cible[r.cible_id].append(enrich_reponse(r, session, lecteur=lecteur, langue=langue))
    return {i: tri_reponses(lues) for i, lues in par_cible.items()}


#  La règle « existe-t-il ET puis-je le voir ? » vit dans `auth/appartenance`
#  (#1028) : c'est une décision de VISIBILITÉ, donc d'autorisation.


def enregistrer_routes_reponses(
    router: APIRouter,
    *,
    rubrique: str,
    modele: type,
    libelle: str,
    rubrique_label: str,
    prefixe_lien: str,
    visible_de: Callable[[Any, Utilisateur], bool],
    titre_de: Callable[[Any], str] = lambda cible: cible.titre,
) -> None:
    """Pose `GET`, `POST` et `DELETE .../{cible_id}/reponses` sur `router`.

    * `rubrique` — le discriminant stocké dans `ReponseCommunaute.rubrique` ;
    * `modele` — la table de la cible, pour vérifier qu'elle existe ;
    * `libelle` — le mot des messages d'erreur (« Annonce », « Idée ») ;
    * `rubrique_label` — ce que lit l'auteur notifié (« votre annonce ») ;
    * `prefixe_lien` — le premier segment du lien construit vers le front.

    🔒 `visible_de` est **obligatoire**, et sans valeur par défaut : c'est la
    règle d'accès de la rubrique (`annonce_visible`, `idee_visible`). Lui donner
    un défaut permissif aurait fait qu'une troisième rubrique, ajoutée sans y
    penser, exposerait ses réponses à tout le monde — un oubli qui ne se voit pas
    à la relecture. Ici il faut l'écrire, donc le décider.

    ⚠️ Ces trois routes vérifiaient l'EXISTENCE de la cible, jamais sa visibilité.
    Tant qu'annonces et idées s'adressaient à tous, cela ne se voyait pas ; le
    public cible (#782, 06/09/2026) l'a rendu exploitable — lire et écrire les
    réponses d'un objet dont on est exclu. Corrigé ici, donc pour les deux
    rubriques à la fois : c'est ce que la fabrique achète.

    ⚠️ `titre_de` est un paramètre et non un attribut supposé : toutes les cibles
    portent aujourd'hui un `titre`, mais l'écrire en dur ferait de cette fabrique
    une promesse que la première cible sans titre briserait — silencieusement,
    puisque l'erreur ne surviendrait qu'à la première notification.
    """

    @router.get("/{cible_id}/reponses", response_model=list[ReponseCommunauteRead])
    def list_reponses(
        cible_id: int,
        session: Session = Depends(get_session),
        user: Utilisateur = Depends(get_current_user),
        request: Request = None,  # injectée par FastAPI ; `None` hors requête
    ):
        exiger_acces(user)
        exiger_cible_visible(session, modele, cible_id, libelle, user, visible_de)
        return reponses_de(
            rubrique, cible_id, session, lecteur=user, langue=langue_de_la_requete(request)
        )

    @router.post("/{cible_id}/reponses", status_code=201, response_model=ReponseCommunauteCreeeRead)
    def create_reponse(
        cible_id: int,
        body: ReponseCreate,
        background_tasks: BackgroundTasks,
        session: Session = Depends(get_session),
        user: Utilisateur = Depends(get_current_user),
        request: Request = None,  # injectée par FastAPI ; `None` hors requête
    ):
        exiger_acces(user)
        #  🔴 LE REFUS OPPOSÉ AUX COMPTES EXTERNES — la règle qui justifiait à elle
        #  seule cette fabrique. Elle a fini de remonter le 06/09 : elle était
        #  encore écrite CINQ fois dans le dépôt, et vit désormais dans
        #  `auth/deps.py`, avec les autres règles d'autorisation.
        exiger_non_externe(user, "répondre")
        contenu = (body.contenu or "").strip()
        if not contenu:
            raise HTTPException(422, "La réponse ne peut pas être vide")
        cible = exiger_cible_visible(session, modele, cible_id, libelle, user, visible_de)

        rep = ReponseCommunaute(
            rubrique=rubrique, cible_id=cible_id, auteur_id=user.id, contenu=contenu
        )
        session.add(rep)
        notifier_nouvelle_reponse(
            session,
            background_tasks,
            createur_id=cible.auteur_id,
            auteur=user,
            rubrique_label=rubrique_label,
            sujet=titre_de(cible),
            extrait=contenu,
            lien_path=lien_element(prefixe_lien, cible_id),
        )
        session.commit()
        session.refresh(rep)
        return {
            "id": rep.id,
            "cible_id": rep.cible_id,
            "auteur_id": rep.auteur_id,
            "contenu": rep.contenu,
            "cree_le": rep.cree_le,
            **auteur_meta(user, session, langue_de_la_requete(request)),
            "peut_supprimer": peut_commenter(rep, user),
        }

    @router.delete("/{cible_id}/reponses/{rep_id}", status_code=204)
    def delete_reponse(
        cible_id: int,
        rep_id: int,
        session: Session = Depends(get_session),
        user: Utilisateur = Depends(get_current_user),
    ):
        """Supprimer une réponse : son auteur, ou un CS/admin."""
        exiger_acces(user)
        exiger_cible_visible(session, modele, cible_id, libelle, user, visible_de)
        rep = ou_404(
            session,
            ReponseCommunaute,
            rep_id,
            "Réponse",
            sous={"rubrique": rubrique, "cible_id": cible_id},
        )
        if not peut_commenter(rep, user):
            raise HTTPException(403, "Vous ne pouvez supprimer que vos propres réponses")
        session.delete(rep)
        session.commit()

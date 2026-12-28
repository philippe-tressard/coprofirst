"""Sérialiser un `Utilisateur` en `UserRead` — bâtiment, rôles, délégations.

Extraite de `routers/auth.py` le 09/09/2026, avec le bloc « profil » : les deux
routeurs qui en sortent (`auth` pour l'inscription et la connexion, `auth_profil`
pour la fiche personnelle) en ont besoin tous les deux.

🔴 **C'est pour cela qu'elle ne pouvait pas rester dans l'un des deux.** Un
`from app.routers.auth import _build_user_read` aurait fait dépendre le second du
premier — un routeur n'est pas une bibliothèque, et le nom souligné disait déjà
qu'il n'était pas fait pour voyager. La duplication aurait suivi au premier champ
ajouté à `UserRead`, comme pour `EvolutionRead` dans les publications (#294).
"""

from __future__ import annotations


from fastapi import Request
from sqlmodel import Session

from app.auth import passkey_admin
from app.auth.moyens_d_entree import a_revoir
from app.models.core import Batiment, Utilisateur
from app.schemas import DelegationAidant, UserRead
from app.utils.batiments import libelle_batiment
from app.utils.destinataires import autres_batiments_a_un_effet
from app.utils.langue import langue_effective
from app.utils.logement import libelle_logement
from app.utils.lots_rattaches import lots_du_compte
from app.utils.messages_api import traduire
from app.utils.noms import nom_affiche
from app.utils.telemetrie_compte import (
    accord_a_demander,
    question_a_poser,
    question_reposee,
    rien_n_est_mesure,
)


def construire_user_read(
    user: Utilisateur, session: Session, request: Request | None = None
) -> UserRead:
    """Le compte, tel que son titulaire le lit — ses libellés dans SA langue (#3392).

    La langue est celle du COMPTE lu (`langue_effective`), sinon de l'appareil : à la
    connexion, aucun compte n'est encore retenu par la requête, et après un changement
    de langue au profil, la réponse doit déjà parler la nouvelle (`langue_de_la_requete`
    lirait l'ancienne, retenue à l'authentification). `None` hors requête : le choix du
    compte, sinon le français.
    """
    from app.utils.delegations_actives import delegations_de_l_aidant, est_aidant_designe

    langue = langue_effective(user, request.headers.get("accept-language") if request else None)
    batiment_nom = None
    if user.batiment_id:
        bat = session.get(Batiment, user.batiment_id)
        if bat:
            batiment_nom = libelle_batiment(bat, langue=langue)
    # Charger les délégations actives où l'utilisateur est aidant
    deleg_rows = delegations_de_l_aidant(session, user.id)
    delegations_aidant = []
    for d in deleg_rows:
        mandant = session.get(Utilisateur, d.mandant_id)
        if mandant:
            delegations_aidant.append(
                DelegationAidant(
                    delegation_id=d.id,
                    mandant_id=mandant.id,
                    mandant_nom=nom_affiche(mandant.prenom, mandant.nom),
                )
            )
    lecture = UserRead.from_orm_with_roles(
        user,
        batiment_nom=batiment_nom,
        delegations_aidant=delegations_aidant,
        #  Active OU en attente : l'entrée « Délégations » (#3001) — rien de plus.
        aidant_designe=bool(deleg_rows) or est_aidant_designe(session, user.id),
    )
    #  Le motif que l'écran montre est celui que le refus lève (403), dans la même
    #  langue : la phrase de la règle, traduite par le catalogue (#3307).
    if lecture.communaute_motif_refus:
        lecture.communaute_motif_refus = traduire(lecture.communaute_motif_refus, langue)[0]
    #  La passkey de l'administrateur inscrit après le lot 1b (#3775) : l'écran suit le champ.
    lecture.passkey_exigee = passkey_admin.passkey_exigee(user)
    lecture.passkey_a_enregistrer = lecture.passkey_exigee and passkey_admin.passkey_a_enregistrer(
        session, user
    )
    lecture.moyens_a_revoir = a_revoir(session, user)
    lecture.sans_mot_de_passe = user.hashed_password is None
    lecture.telemetrie_a_demander = accord_a_demander(user)
    lecture.telemetrie_question_a_poser = question_a_poser(user)
    lecture.telemetrie_question_reposee = question_reposee(user)
    lecture.telemetrie_muette = rien_n_est_mesure(user)
    lecture.regle_autres_batiments_mail = autres_batiments_a_un_effet(session, user.id)
    #  Le logement, nommé par le serveur pour le site ET l'app iOS (#2500).
    lecture.libelle_logement = (
        libelle_logement(
            lots_du_compte(session, user.id), batiment_nom or "", user.etage, langue=langue
        )
        or None
    )
    return lecture

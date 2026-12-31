"""Supprimer un compte — **une seule façon**, pour l'administration comme pour la purge.

## Pourquoi ce module (#1580, 04/10/2026)

La suppression vivait dans le routeur (`routers/admin/utilisateurs.supprimer_utilisateur`).
La purge automatique des comptes inactifs doit faire **exactement** la même chose :
une seconde écriture divergerait le jour où la première apprend une table de plus
— c'est ce qui était arrivé à la liste tenue à la main que `purge_referentielle`
a remplacée (#546). Le corps est donc ici, et le routeur comme la purge l'appellent.

## Ce qu'elle fait des objets de la personne

Les onze premières étapes portent des règles MÉTIER (remettre un statut d'import,
retirer une entrée d'un `..._json`, délier plutôt que supprimer un badge) et
passent en premier. `purger` ramasse ensuite le reste en lisant les métadonnées :
une référence obligatoire part avec le compte, une facultative est déliée.

✅ **Les affaires restent, sans nom** (arbitrage du 10/10/2026, #1688, qui
inverse celui du 28/08) : une affaire, son fil et ses messages sont la mémoire
de la copropriété. Leur `auteur_id` est facultatif, donc délié, et l'écran dit
« Ancien résident » (`utils/noms.nom_auteur`), comme la ligne « Mail reçu de … » d'un
courriel versé (`utils/entete_compte_supprime`). Ce qui n'appartient qu'à la personne
part toujours avec elle. 🔒 `test_suppression_compte_anonymise.py`.

## Ce qu'elle ne fait pas

Ni `commit`, ni journal : l'appelant décide de la transaction, et c'est lui qui
sait **qui** supprime — l'administrateur nommé, ou personne (la purge).
"""

from __future__ import annotations

import json

from sqlalchemy import func, or_, update
from sqlmodel import Session, SQLModel, select

from app.auth.adresse_compte import normaliser_adresse
from app.models.core import (
    CommandeAcces,
    DemandeModificationProfil,
    HistoriqueSauvegarde,
    LocationBail,
    LotImport,
    Mandat,
    Notification,
    PasswordResetToken,
    RefreshToken,
    StatutImport,
    StatutLotImport,
    UserLot,
    Utilisateur,
)
from app.models.bailleur import NatureGeste
from app.models.communaute import PetiteAnnonce
from app.utils.acces_bail import objets_remis
from app.utils.demandes_acces.conservation import oublier_le_remettant
from app.utils.demandes_acces.stock import sortir_du_stock
from app.utils.entete_compte_supprime import retirer_le_nom
from app.utils.historique_bail import tracer
from app.utils.fichiers_sans_porteur import effacer_apres_validation
from app.utils.lots_delegues import eteindre
from app.utils.photos import parse_photos
from app.utils.purge_referentielle import purger
from app.utils.rapprochement_noms import rien_que_son_nom
from app.utils.saisi_pour import CHAMPS
from app.utils.telemetrie_compte import effacer_telemetrie
from app.utils.types_acces import TYPES_ACCES

#: Ce qu'un compte supprimé LAISSE, sans nom (#1688, #1821 — arbitrages du
#: 10/10/2026) : la référence est facultative, la purge la délie, l'écran dit
#: « Ancien résident » (`utils/noms.nom_auteur`) — ou ne nomme personne, sur une
#: demande de badge (#4370).
CONTENUS_GARDES: dict[tuple[str, str], str] = {
    ("ticket", "auteur_id"): "un dossier — la mémoire de la copropriété, le carnet d'entretien",
    ("ticket_evolution", "auteur_id"): "le fil d'un dossier",
    ("message_ticket", "auteur_id"): "un message dans un dossier",
    ("evenement", "auteur_id"): "un évènement (table ancienne, migrée en 0212)",
    ("evenement_evolution", "auteur_id"): "le fil d'un évènement",
    ("document", "publie_par_id"): "un document de la copropriété",
    ("diagnostic_rapport", "publie_par_id"): "un rapport de diagnostic",
    ("regle_residence", "cree_par_id"): "une règle de la résidence",
    ("annonce_hall", "auteur_id"): "une annonce affichée dans le hall",
    ("sondage", "auteur_id"): "une consultation de la copropriété",
    ("vote_sondage", "user_id"): "un vote — sans lui, le résultat d'un sondage clos changerait",
    ("commentaire_sondage", "auteur_id"): "une réplique dans un échange où d'autres ont répondu",
    ("idee", "auteur_id"): "une idée, que d'autres ont soutenue",
    ("question_reglement", "auteur_id"): (
        "une question au règlement — sa réponse relue a pu nourrir la FAQ, et la question "
        "évite au conseil de repayer la même"
    ),
    ("vote_idee", "user_id"): "un soutien — sans lui, le compte d'une idée changerait",
    ("reponse_communaute", "auteur_id"): "une réplique dans un échange où d'autres ont répondu",
    ("notation_prestataire", "auteur_id"): "l'évaluation collective d'un prestataire",
    ("objet_commun", "vu_par_id"): "la dernière fois qu'une clé ou un matériel a été vu",
    ("detention_objet", "detenteur_id"): (
        "une clé ou un matériel de la copropriété encore dehors : l'exemplaire reste compté "
        "sorti, chez un « Ancien résident »"
    ),
    ("detention_objet", "saisi_par_id"): "qui a enregistré la sortie d'une clé ou d'un matériel",
    ("detention_objet", "rendu_par_id"): "qui a enregistré son retour ou sa perte",
    ("etape_demande_acces", "fait_par_id"): "qui a fait une étape d'une demande de badge",
    ("commande_acces", "remis_par_id"): "qui a remis un badge à un autre résident",
    (
        "delegation",
        "cree_par_id",
    ): "qui a créé une délégation — elle appartient aux deux personnes liées",
}

#: Ce qui PART avec le compte : la référence est obligatoire, la purge supprime
#: la ligne. Une table neuve qui référence un compte se range ICI ou ci-dessus —
#: 🔒 `test_references_au_compte_declarees.py` refuse une référence obligatoire
#: que personne n'a classée : c'est ainsi que les affaires partaient sans que
#: personne l'ait décidé.
CONTENUS_PERSONNELS: dict[tuple[str, str], str] = {
    ("user_lot", "user_id"): "le lien de la personne à ses lots",
    ("refresh_token", "user_id"): "une session",
    ("password_reset_token", "user_id"): "un lien de mot de passe oublié",
    ("email_verification_token", "user_id"): "un lien de vérification d'adresse",
    ("notification", "destinataire_id"): "une notification adressée à la personne",
    ("appareil", "utilisateur_id"): "un téléphone qui sonne pour la personne (#2493)",
    ("jeton_montre", "utilisateur_id"): "une montre qui lit la cloche de la personne (#2771)",
    ("television", "utilisateur_id"): "une TV qui lit ce que voit la personne (#3182)",
    ("passkey", "utilisateur_id"): "une passkey de la personne (#3775)",
    ("code_connexion_app", "utilisateur_id"): "un code de connexion à l'app (#3905)",
    ("identite_externe", "utilisateur_id"): "le lien de la personne à Google ou Apple (#3775)",
    ("commande_acces", "user_id"): "une demande de badge de la personne",
    ("demande_modification_profil", "utilisateur_id"): "une demande sur son propre profil",
    ("demande_suppression_compte", "utilisateur_id"): (
        "la demande d'effacement elle-même ; le journal de sécurité garde le traitement (#2699)"
    ),
    ("delegation", "mandant_id"): "une délégation donnée par la personne",
    ("delegation", "aidant_id"): "une délégation reçue par la personne",
    ("mandat", "bailleur_id"): "un mandat de gestion de la personne",
    ("mandat", "mandataire_id"): "un mandat confié à la personne",
    ("location_bail", "bailleur_id"): "le bail d'un lot de la personne (étape 10)",
    ("petite_annonce", "auteur_id"): "une offre personnelle, avec ses moyens de contact",
    ("signalement", "signale_par_id"): "une démarche personnelle ; la modération garde sa décision",
    ("masquage_auteur", "masque_par_id"): "un masque que la personne a posé (#2861)",
    ("masquage_auteur", "auteur_id"): "un masque posé sur la personne : il ne vise plus personne",
    ("arrivee_declaree", "utilisateur_id"): "ce que la personne a dit de son arrivée (#4130)",
    ("depart_compte", "utilisateur_id"): (
        "le suivi de son départ : dates, motif du conseil (#4132) — sans objet, le compte parti"
    ),
    ("avis", "auteur_id"): (
        "un avis nominatif sur l'application, publié avec l'accord de son auteur (#2075)"
    ),
}


#: Les contenus PERSONNELS dont la référence est facultative : la purge les délierait,
#: c'est une étape de `supprimer_compte` qui les supprime. Chacun dit laquelle.
SUPPRIMES_PAR_UNE_ETAPE: dict[tuple[str, str], str] = {
    ("location_bail", "bailleur_id"): (
        "facultative depuis #3778 (le bail d'un lot sans copropriétaire inscrit) ; "
        "l'étape 10 supprime les baux de la personne"
    ),
    ("commande_acces", "user_id"): (
        "facultative depuis #4370 (la demande d'une personne sans compte) ; "
        "l'étape 3 supprime les demandes du compte"
    ),
}


#: Ce que la suppression fait d'une colonne SANS clé étrangère qui désigne un compte.
DELIEE = "déliée par l'étape 12 : l'identifiant passe à vide, le fait reste"
EFFACEE_AVEC_LA_MESURE = "la ligne part avec la mesure d'audience (étape 0, `effacer_telemetrie`)"

#: Les colonnes qui désignent un compte SANS clé étrangère (#3805) : `purger` ne voit
#: que les clés déclarées, et ces colonnes gardaient l'identifiant d'un compte supprimé,
#: qu'une sauvegarde restaurée relie à nouveau à la personne. Chacune dit ce que la
#: suppression en fait. 🔒 `test_suppression_compte_restes.py` refuse une colonne
#: `*_id` sans clé que personne n'a classée, et vérifie par le geste qu'aucune ne
#: garde l'identifiant.
COMPTES_SANS_CLE: dict[tuple[str, str], str] = {
    ("versement_courriel", "transfere_par_id"): DELIEE,
    ("versement_courriel", "valide_par_id"): DELIEE,
    ("courriel_a_classer", "classe_par_id"): DELIEE,
    ("point_conseil", "valide_par_id"): DELIEE,
    ("point_conseil_present", "valide_par_id"): DELIEE,
    ("point_conseil_commentaire", "saisi_par_id"): DELIEE,
    ("affaire_liee", "fusion_ecartee_par_id"): DELIEE,
    ("evenement", "saisi_pour_user_id"): DELIEE,
    ("telemetry_event", "user_id"): EFFACEE_AVEC_LA_MESURE,
    ("presence_mensuelle", "user_id"): EFFACEE_AVEC_LA_MESURE,
    ("defi_passkey", "utilisateur_id"): (
        "un défi de cinq minutes, qui part de lui-même (`auth/passkeys_defis`)"
    ),
    ("tentative_externe", "utilisateur_id"): (
        "un aller-retour d'un quart d'heure, qui part de lui-même (`auth/identites_externes`)"
    ),
}


def supprimer_compte(session: Session, user_id: int) -> dict[str, int]:
    """Efface le compte `user_id` et ce qui en dépend. Rend le compte par table.

    ⚠️ Ne fait **pas** de `commit` et ne journalise rien (voir l'en-tête).
    """
    # 0. Télémétrie (RGPD art. 17) — évènements, présence et dernière visite (#1629)
    effacer_telemetrie(session, user_id)

    # 0 bis. Son nom en tête des courriels versés aux dossiers (#4137) : il vit dans le
    #  TEXTE. Avant tout le reste : l'auteur et « Saisi pour », déliés plus bas, disent
    #  quelles lignes sont les siennes.
    if (compte := session.get(Utilisateur, user_id)) is not None:
        retirer_le_nom(session, compte)
        oublier_le_remettant(session, compte)

    # 1. Tokens d'authentification
    for t in session.exec(select(RefreshToken).where(RefreshToken.user_id == user_id)).all():
        session.delete(t)
    for t in session.exec(
        select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)
    ).all():
        session.delete(t)

    # 2. UserLot + nettoyage utilisateurs_json dans LotImport + reset statut
    user_lots = session.exec(select(UserLot).where(UserLot.user_id == user_id)).all()
    lot_ids = {ul.lot_id for ul in user_lots}
    for ul in user_lots:
        session.delete(ul)
    if lot_ids:
        for imp in session.exec(select(LotImport).where(LotImport.lot_id.in_(lot_ids))).all():  # type: ignore
            users = json.loads(imp.utilisateurs_json or "[]")
            nouveau = [e for e in users if e.get("user_id") != user_id]
            if len(nouveau) != len(users):
                imp.utilisateurs_json = json.dumps(nouveau, ensure_ascii=False)
                if not nouveau and imp.statut != StatutLotImport.ignore:
                    imp.statut = (
                        StatutLotImport.lot_lie if imp.lot_id else StatutLotImport.en_attente
                    )
                    imp.resolu_le = None
                session.add(imp)

    #  Son aidant tenait ces lots de lui : sans délégation, la copie passerait pour la sienne.
    eteindre(session)

    # 3. Commandes d'accès
    for c in session.exec(select(CommandeAcces).where(CommandeAcces.user_id == user_id)).all():
        session.delete(c)

    # 4. Notifications
    for n in session.exec(
        select(Notification).where(Notification.destinataire_id == user_id)
    ).all():
        session.delete(n)

    #  5. Les votes RESTENT, sans nom (#1821) : les supprimer changeait le
    #  résultat d'un sondage clos. La purge délie leur `user_id`, facultatif.

    # 6. Demandes modification profil
    for d in session.exec(
        select(DemandeModificationProfil).where(DemandeModificationProfil.utilisateur_id == user_id)
    ).all():
        session.delete(d)
    for d in session.exec(
        select(DemandeModificationProfil).where(DemandeModificationProfil.traite_par_id == user_id)
    ).all():
        d.traite_par_id = None
        session.add(d)

    # 7. Mandats (bailleur ou mandataire)
    for m in session.exec(
        select(Mandat).where(or_(Mandat.bailleur_id == user_id, Mandat.mandataire_id == user_id))
    ).all():
        session.delete(m)

    #  8. Les badges RESTENT sur leur lot (arbitrage du 23/09/2026, #1194) : la
    #  purge délie `user_id`, désormais facultatif. Ils étaient supprimés, et
    #  avec eux la trace d'objets physiques toujours en circulation. Sans lot, un badge
    #  n'est plus à personne, et n'est pas en réserve pour autant (#4370).
    for type_acces in TYPES_ACCES.values():
        porte = type_acces.modele
        for objet in session.exec(
            select(porte).where(porte.user_id == user_id, porte.lot_id == None)  # noqa: E711
        ).all():
            objet.user_id = None
            sortir_du_stock(objet)
            session.add(objet)
    #  9. Les lignes d'import perdent ce compte ; une ligne résolue le reste —
    #  son badge existe toujours.
    for type_acces in TYPES_ACCES.values():
        modele = type_acces.modele_import
        for ligne in session.exec(
            select(modele).where(
                or_(
                    modele.user_proprietaire_id == user_id,
                    modele.user_locataire_id == user_id,
                )
            )
        ).all():
            if ligne.user_proprietaire_id == user_id:
                ligne.user_proprietaire_id = None
            if ligne.user_locataire_id == user_id:
                ligne.user_locataire_id = None
            if ligne.statut == StatutImport.proprietaire_lie and not ligne.user_proprietaire_id:
                ligne.statut = StatutImport.en_attente
            session.add(ligne)

    # 10. LocationBail : locataire → nullifier ; bailleur → supprimer bail + objets remis
    for bail in session.exec(
        select(LocationBail).where(LocationBail.locataire_id == user_id)
    ).all():
        bail.locataire_id = None
        session.add(bail)
    for bail in session.exec(select(LocationBail).where(LocationBail.bailleur_id == user_id)).all():
        #  Sans auteur : le bail part avec le compte. Son historique lui survit (#3974).
        tracer(session, bail, NatureGeste.supprime, None, [{"champ": "compte_bailleur"}])
        for obj in objets_remis(session, bail.id):
            session.delete(obj)
        session.delete(bail)

    # 11. HistoriqueSauvegarde — nullifier la référence optionnelle
    for h in session.exec(
        select(HistoriqueSauvegarde).where(HistoriqueSauvegarde.declenchee_par_user_id == user_id)
    ).all():
        h.declenchee_par_user_id = None
        session.add(h)

    # 12. Les colonnes SANS clé étrangère qui désignent le compte (#3805) : `purger`
    #  ne les voit pas. Le fait qu'elles portaient (une dérogation, une validation en
    #  l'état) vit dans sa propre colonne : seul l'identifiant part.
    _effacer_son_nom_saisi(session, user_id)
    _delier_sans_cle(session, user_id)

    # 13. Ses fichiers — photo de profil, photos de ses petites annonces —, relevés
    #  AVANT que `purger` emporte les annonces, effacés après la validation.
    _effacer_ses_fichiers(session, user_id)

    #  🔴 Le reste — et « le reste » est la majorité (#546, 28/08/2026).
    #
    #  Le modèle compte plus de cinquante références à `utilisateur`, dont une
    #  majorité obligatoires. Vingt-six tables n'étaient nettoyées nulle part —
    #  publications, tickets, messages, idées, sondages, signalements… Faute de
    #  clés vérifiées, la suppression réussissait quand même, et laissait en base
    #  des lignes pointant vers un compte disparu.
    #
    #  ⚠️ Une liste tenue à la main ne peut pas suivre : c'est bien ce qui s'est
    #  passé. `purger` LIT les métadonnées au lieu de les réciter.
    session.flush()
    return purger(session, "utilisateur", user_id)


def _effacer_son_nom_saisi(session: Session, user_id: int) -> None:
    """« Saisi pour » un compte peut garder AUSSI son nom et son adresse en clair (le dossier
    « Démarches d'emménagement », `ticket_arrivant`) : `copie_auteur.proprietaire` s'y replierait
    et signerait encore de son nom (#3303). Un courriel transféré AVANT son inscription les pose
    sans compte : à son adresse, l'adresse part, et le nom s'il ne dit que cette personne — un
    couple ou un parent peut la partager. Une personne extérieure garde les siens.
    Joué AVANT de délier, qui efface l'identifiant lu ici."""
    compte, nom, adresse = CHAMPS
    personne = session.get(Utilisateur, user_id)
    sienne = normaliser_adresse(personne.email if personne else None)
    for t in SQLModel.metadata.tables.values():
        if compte not in t.c:
            continue
        session.execute(update(t).where(t.c[compte] == user_id).values({nom: None, adresse: None}))
        if not sienne:
            continue
        a_son_adresse = select(t.c.id, t.c[nom]).where(
            t.c[compte].is_(None), func.lower(func.trim(t.c[adresse])) == sienne
        )
        for ligne, saisi in session.execute(a_son_adresse).all():
            partis = {adresse: None}
            if rien_que_son_nom(saisi, personne.prenom, personne.nom):
                partis[nom] = None
            session.execute(update(t).where(t.c.id == ligne).values(partis))


def _delier_sans_cle(session: Session, user_id: int) -> None:
    tables = SQLModel.metadata.tables
    for (table, colonne), traitement in COMPTES_SANS_CLE.items():
        if traitement == DELIEE:
            t = tables[table]
            session.execute(update(t).where(t.c[colonne] == user_id).values({colonne: None}))


def _effacer_ses_fichiers(session: Session, user_id: int) -> None:
    """Relevés avant que `purger` emporte les annonces ; partis après la validation, s'ils
    ne sont plus cités (`fichiers_sans_porteur`, la règle de tout geste qui lâche un fichier)."""
    compte = session.get(Utilisateur, user_id)
    urls = [compte.photo_url] if compte else []
    for annonce in session.exec(select(PetiteAnnonce).where(PetiteAnnonce.auteur_id == user_id)):
        urls += parse_photos(annonce.photos_json)
    effacer_apres_validation(session, urls)


__all__ = ["supprimer_compte"]

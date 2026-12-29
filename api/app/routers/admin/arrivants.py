"""Admin — Accueil d'un arrivant, baux locatifs et fiche d'arrivée.

Extrait de `admin.py` (2057 lignes) le 06/08/2026, sans modification de logique.
Voir `__init__.py` pour la règle de découpage.
"""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select
from app.auth.deps import get_current_user, require_cs_or_admin
from app.database import get_session
from app.models.core import (
    AgCsInfo,
    MembreSyndic,
    Notification,
    StatutUtilisateur,
    SyndicInfo,
    Utilisateur,
)
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.limiter import LIMITE_RENDU_PDF, limiter
from app.utils.annuaire import membres_du_conseil, membres_du_syndic
from app.utils.destinataires import syndic_principal as _syndic_principal
from app.utils.syndic import nom_du_syndic
from app.utils.consignes_arrivant import (
    Consigne,
    Consignes,
    consignes_en_html,
    enregistrer_consignes,
    lire_consignes,
)
from app.utils.consignes_anglais import consignes_servies
from app.utils.langue import langue_admise, langue_de_la_requete
from html import escape
from typing import Optional
from app.utils.noms import nom_affiche
from app.utils import bienvenue_groupe
from app.utils.annonce_arrivee import creer_annonce_arrivee
from app.utils.journal_securite import journaliser_securite

#  Les trois gestes de l'accueil vivent côte à côte : le ticket de suivi,
#  l'annonce aux voisins, et le message d'arrivée avec ses consignes.
from app.utils.courriel_arrivee import FICHE_CONSIGNES, destinataires_arrivee
from app.utils.courriel_arrivee import envoyer as envoyer_message_arrivee
from app.utils.ticket_arrivant import creer_ticket_arrivant, ticket_arrivant_existant
from app.utils.arrivee_declaree import demarche_envoyee
from app.utils.nom_interphone import (
    demander_au_conseil,
    membres_de_l_interphone,
    nom_demande,
)
from app.utils.recuperer import ou_404
from app.utils.cloche import redactions, sonner_systeme
from app.utils.config_site import config_site
from app.utils.liens import adresse_du_site, nom_site
from app.utils.logo import logo_televerse_png
from app.utils.palettes import CLE_PALETTE


#: Le titre de l'accueil — posé, puis recherché pour ne pas déclarer deux fois (#2163).
TITRE_BIENVENUE = "Bienvenue dans la résidence !"

router = APIRouter()


class AccueilArrivantBody(CorpsRecu):
    batiment: Optional[TexteCourt] = None
    ancien_resident: Optional[TexteCourt] = None
    ancien_resident_inconnu: bool = False
    #: Le nom pour l'interphone et la boîte aux lettres, s'il diffère de celui du compte. Absent :
    #: celui que la personne a déclaré (#4130).
    nom_interphone: Optional[str] = Field(default=None, max_length=120)


class AccueilParLeConseil(AccueilArrivantBody):
    #: Le message de bienvenue part aussi au groupe : le conseil le confirme (#4342). Fermé par
    #: défaut — l'écran coche la case, pas le serveur —, et absent de la démarche de l'arrivant.
    partager_whatsapp: bool = False


class AccueilArrivantResultat(BaseModel):
    """Ce que l'accueil d'un arrivant a déclenché — typé le 05/11/2026 (#2522)."""

    ok: bool = True
    notifications_envoyees: int
    email_syndic: bool
    #: Le NUMÉRO du ticket de suivi, `None` s'il existait déjà.
    ticket_suivi: Optional[str] = None
    annonce_publiee: bool
    #: Les consignes sont sorties de l'application : c'est ce qui coupe la
    #: diffusion du ticket.
    consignes_transmises: bool
    #: Ce qu'il est advenu du message au groupe : la case cochée n'est pas l'envoi.
    groupe: bienvenue_groupe.IssueGroupe = "non_demande"


def _declencher_accueil_arrivant(
    user: Utilisateur,
    body: AccueilArrivantBody,
    background_tasks: BackgroundTasks,
    session: Session,
    allow_repeat: bool = False,
    groupe_confirme_par: Optional[Utilisateur] = None,
):
    """Déclenche les actions d'accueil pour un nouvel arrivant résidentiel.

    `groupe_confirme_par` : le membre du conseil qui envoie le message au groupe.
    """
    if not user.actif:
        raise HTTPException(400, "Le compte doit être actif pour déclarer un nouvel arrivant")

    statuts_residentiels = {
        StatutUtilisateur.copropriétaire_résident,
        StatutUtilisateur.copropriétaire_bailleur,
        StatutUtilisateur.locataire,
    }
    if user.statut not in statuts_residentiels:
        raise HTTPException(400, "Cette démarche est réservée aux profils résidentiels")

    if not allow_repeat:
        #  Une démarche par compte : le compte se verrouille jusqu'au commit (#4235).
        session.exec(select(Utilisateur.id).where(Utilisateur.id == user.id).with_for_update())
        #  🔴 La notification seule ne suffisait pas (#2163) : son destinataire peut
        #  la supprimer (`DELETE /notifications/{id}`), puis redéclencher la démarche
        #  — et le syndic et le conseil recevaient à nouveau courriels et
        #  notifications. L'affaire de suivi, elle, n'est pas à lui : il ne
        #  l'efface pas. Le conseil garde la relance (`allow_repeat=True`).
        deja_declenche = (
            ticket_arrivant_existant(session, user.id)
            or session.exec(
                select(Notification).where(
                    Notification.destinataire_id == user.id,
                    #  Rédigée dans la langue de son destinataire (#3298) : l'une ou l'autre.
                    Notification.titre.in_(redactions(TITRE_BIENVENUE)),
                )
            ).first()
        )
        if deja_declenche:
            raise HTTPException(
                409, "La démarche Nouvel Arrivant a déjà été déclarée pour ce compte"
            )

    nom_complet = nom_affiche(user.prenom, user.nom)
    bat = body.batiment or ""
    ancien = body.ancien_resident or ""
    inscrire = nom_demande(session, user, body.nom_interphone)
    bat_str = f", {bat}" if bat else ""
    ancien_str = f" (ancien résident : {ancien})" if ancien else ""
    nb_notifs = 0

    # ── A. Notification unique regroupée → arrivant ───────────────────────────
    demarches: list[str] = []

    # Syndic principal (pour l'email BAL)
    syndic_principal: MembreSyndic | None = _syndic_principal(session)
    if syndic_principal:
        demarches.append(
            f"• Demande d'étiquette boîte aux lettres transmise au syndic{bat_str}{ancien_str}."
        )

    membres = membres_de_l_interphone(session, user.batiment_id)
    if membres:
        demarches.append(
            f"• Demande d'ajout sur l'interphone transmise au Conseil Syndical{bat_str}{ancien_str}."
        )

    # Corps en HTML : `safeRichContent()` côté front bascule en mode HTML dès qu'une
    # balise est détectée et ne convertit alors plus les `\n` en `<br>`. Tout le
    # corps doit donc être structuré, sinon l'ajout du lien écraserait la mise en
    # forme. Bénéfice au passage : les `**gras**` de l'ancienne version, qui
    # s'affichaient avec leurs astérisques (aucun rendu markdown côté front),
    # deviennent de vrais `<strong>`.
    demarches_html = ""
    if demarches:
        # Les puces arrivent préfixées « • » (format texte) — on les retire au
        # profit d'un vrai <ul>.
        items = "".join(f"<li>{escape(d.lstrip('• ').strip())}</li>" for d in demarches)
        demarches_html = f"<p><strong>Démarches initiées en votre nom</strong></p><ul>{items}</ul>"

    FICHE_URL = FICHE_CONSIGNES

    sonner_systeme(
        session,
        "compte",
        destinataire_id=user.id,
        type="system",
        titre=TITRE_BIENVENUE,
        corps=(
            f"<p>Bienvenue {escape(user.prenom)} ! Nous sommes heureux de vous "
            "accueillir dans notre résidence. Vous trouverez dans cette application "
            "toutes les informations pratiques : actualités, documents, contacts "
            "et services.</p>"
            "<p><strong>Consignes de la copropriété</strong><br>"
            "Règlement intérieur, consignes de tri, modalités d'accès, "
            "stationnement et contacts utiles sont réunis dans votre fiche "
            f'd\'accueil : <a href="{FICHE_URL}" target="_blank" rel="noopener">'
            "consulter les consignes de la copropriété</a>.</p>" + demarches_html
        ),
        lien=FICHE_URL,
    )
    nb_notifs += 1

    # ── B. Notification interphone → CS du bâtiment + gestionnaire du site ─────
    demander_au_conseil(session, membres, nom_complet, bat_str, ancien_str, bool(inscrire))
    nb_notifs += len(membres)

    # ── C. LE MESSAGE D'ARRIVÉE → syndic, arrivant, ET conseil du bâtiment ────
    #  Un seul modèle — `nouvel_arrivant_bal` — adapté à ses trois publics par
    #  `role_destinataire`. Le récit complet, et pourquoi un second modèle a
    #  failli naître, sont dans `utils/courriel_arrivee`.
    #
    #  ⚠️ Les membres passés ici sont ceux que la section B vient de notifier :
    #  le courriel ne doit atteindre personne d'autre.
    destinataires = destinataires_arrivee(
        session,
        user,
        syndic_principal=syndic_principal,
        membres_cs_notifies=set(membres),
    )
    #  🔴 Ce booléen décide de la DIFFUSION du ticket ci-dessous : quand les
    #  consignes sont parties au résident ET au conseil, la diffusion ferait un
    #  second message disant la même chose, le même jour, aux mêmes personnes.
    consignes_transmises = envoyer_message_arrivee(
        session,
        background_tasks,
        destinataires,
        nom_complet=nom_complet,
        batiment=bat,
        ancien_resident=ancien,
        a_inscrire=inscrire,
    )

    # ── D. LE TICKET DE SUIVI ────────────────────────────────────────────────
    #  🔴 Signalé le 07/09/2026 : *« le syndic n'a rien fait depuis deux semaines
    #  et le locataire a créé lui-même un ticket »*.
    #
    #  Tout ce qui précède ENVOIE : une notification qui se lit une fois puis
    #  quitte la pile, un e-mail qui tombe dans une boîte. Rien ne mesurait le
    #  FAIT — la démarche réalisée — et personne ne voyait que ça traînait.
    #  C'est `standards/04` §14 : observer la chose, pas son enregistrement.
    #
    #  ⚠️ Les notifications restent : elles PRÉVIENNENT, le ticket SUIT. Retirer
    #  l'alerte immédiate au profit d'une ligne dans une liste aurait échangé un
    #  défaut contre un autre.
    ticket = creer_ticket_arrivant(
        session,
        user,
        nom_complet=nom_complet,
        batiment=bat,
        ancien=ancien,
        demarches=demarches,
        vers_syndic=bool(syndic_principal) and not consignes_transmises,
        vers_cs=bool(membres) and not consignes_transmises,
        a_inscrire=inscrire,
    )

    # ── E. L'ANNONCE AUX VOISINS ─────────────────────────────────────────────
    #  Demandé le 07/09/2026 : une actualité de bienvenue, avec le bâtiment et
    #  l'étage — et SANS aucune donnée personnelle.
    #
    #  ⚠️ Ce qui n'y entre jamais est écrit noir sur blanc dans
    #  `utils/annonce_arrivee.CHAMPS_INTERDITS`, et un test construit l'annonce
    #  depuis un compte dont l'e-mail, le téléphone et le nom du propriétaire
    #  sont remplis de valeurs reconnaissables. Une intention ne survit pas au
    #  premier enrichissement du gabarit ; un contrôle, oui.
    annonce = creer_annonce_arrivee(session, user, nom_complet=nom_complet, ancien=ancien)

    # ── Persister le choix en base ───────────────────────────────────────────
    user.demarche_arrivant = "nouvel_arrivant"
    demarche_envoyee(session, user.id)

    groupe, au_groupe = (
        bienvenue_groupe.retenir(session, user) if groupe_confirme_par else ("non_demande", None)
    )
    session.commit()
    if au_groupe and groupe_confirme_par:
        bienvenue_groupe.envoyer(session, au_groupe, user, groupe_confirme_par, background_tasks)
    return {
        "ok": True,
        "notifications_envoyees": nb_notifs,
        "email_syndic": bool(syndic_principal and syndic_principal.email),
        #  Le numéro, pas un booléen : l'écran peut y renvoyer, et le compte rendu
        #  d'une MEP peut le retrouver. `None` quand le ticket existait déjà.
        "ticket_suivi": ticket.numero if ticket else None,
        "annonce_publiee": bool(annonce),
        #  Le compte rendu dit si les consignes sont sorties de l'application —
        #  c'est ce fait, et lui seul, qui a coupé la diffusion du ticket.
        "consignes_transmises": consignes_transmises,
        "groupe": groupe,
    }


@router.post("/utilisateurs/{user_id}/accueil-arrivant", response_model=AccueilArrivantResultat)
def accueil_arrivant(
    user_id: int,
    body: AccueilParLeConseil,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    admin: Utilisateur = Depends(require_cs_or_admin),
):
    """Déclenche les actions d'accueil pour un nouvel arrivant résidentiel (CS/Admin)."""
    user = ou_404(session, Utilisateur, user_id, "Utilisateur")
    rendu = _declencher_accueil_arrivant(
        user,
        body,
        background_tasks,
        session,
        allow_repeat=True,
        groupe_confirme_par=admin if body.partager_whatsapp else None,
    )
    if rendu["groupe"] == "programme":
        #  L'annonce porte le nom de l'arrivant : qui l'a envoyée au groupe ne se lit qu'ici.
        journaliser_securite("bienvenue_publiee", acteur_id=admin.id, cible_id=user_id)
    return rendu


@router.post("/me/accueil-arrivant", response_model=AccueilArrivantResultat)
def accueil_arrivant_me(
    body: AccueilArrivantBody,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Self-service : l'utilisateur déclare lui-même son arrivée dans la résidence."""
    ancien = (body.ancien_resident or "").strip()
    if not ancien and not body.ancien_resident_inconnu:
        raise HTTPException(
            422, "Le nom de l'ancien résident est requis (ou cochez 'Je ne sais pas')."
        )
    if body.ancien_resident_inconnu:
        body.ancien_resident = "Ne sait pas"
    return _declencher_accueil_arrivant(user, body, background_tasks, session, allow_repeat=False)


# ── Gestion manuelle des baux locatifs ────────────────────────────────────────

#  🔴 DEUX ENDPOINTS RETIRÉS LE 13/09/2026, SUR OBSERVATION (#808).
#
#  `POST /admin/baux/{id}/lier-locataire/{user}` — rattacher à la main un compte
#  locataire à son bail — et `GET /admin/baux` — la liste qui devait l'alimenter.
#
#  L'arbitrage du 06/09 était *« garder et observer »* : on ne savait pas si
#  l'auto-match échouait en pratique. Le relevé qui permet d'observer est livré
#  depuis le 07/09 (`GET /admin/audit/baux-sans-locataire`, onglet **Audit lots**),
#  et il a répondu : **tous les baux en cours ont leur locataire rattaché.**
#
#  Le cas ne s'est jamais présenté. Un endpoint d'écriture que rien n'appelle est
#  une surface exposée sans usage ; le garder « au cas où » revient à maintenir
#  une capacité que personne n'éprouve. L'historique git le rend en une commande
#  le jour où le besoin apparaît — et ce jour-là, le relevé dira AUSSI pourquoi
#  l'auto-match a échoué, ce qui est la vraie question (un écart d'orthographe,
#  un lot mal importé et une ambiguïté réelle n'appellent pas le même remède).
#
#  ⚠️ Le RELEVÉ reste, lui : c'est lui qui surveille, et c'est ce qui permet de
#  rouvrir la question sur un fait plutôt que sur une intuition.


# ── Fiche arrivant (génération dynamique) ────────────────────────────────────


#: Le nom du PDF de la fiche, dans sa langue (comme `manuel.NOM_DU_FICHIER`).
NOM_DE_LA_FICHE = {"fr": "fiche-arrivant", "en": "welcome-sheet"}


@router.get("/fiche-arrivant")
@limiter.limit(LIMITE_RENDU_PDF)
def get_fiche_arrivant(
    request: Request,
    langue: Literal["fr", "en"] | None = None,
    format: Literal["html", "pdf"] = "html",
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(get_current_user),
):
    """Génère la fiche arrivant à partir des données annuaire actuelles.

    `langue` se choisit à l'impression (#3338) ; sans elle, celle du lecteur — son choix,
    sinon son appareil (`langue_de_la_requete`).

    `format=pdf` la rend en PDF A4, une feuille quel que soit le navigateur qui
    l'imprime (`fiche_arrivant_css.CSS_PDF`) : c'est elle que le site ouvre. Le HTML
    reste servi par défaut, au contrat des apps.
    """
    #  La liste fermée dès l'entrée : la suite ne voit que ses constantes (#3338).
    langue = langue_admise(langue or langue_de_la_requete(request))
    consignes_lues, langue_consignes = consignes_servies(session, langue)
    from app.utils import horloge
    from fastapi.responses import HTMLResponse
    from app.utils.fiche_arrivant import generer_fiche_arrivant

    #  🔴 « même logique que GET /admin/annuaire » : c'était vrai, et c'était le
    #  problème (#852). Trente et une lignes identiques, et deux divergences déjà
    #  installées — dont `est_gestionnaire_site`, qui ne disait pas la même chose
    #  ici et là pour l'identifiant 0. La composition vit dans `utils/annuaire`.
    ag = session.exec(select(AgCsInfo)).first()
    cs_membres = membres_du_conseil(session, langue=langue)
    syndic_info = session.exec(select(SyndicInfo)).first()
    syndic_membres = membres_du_syndic(session)

    #  Une lecture de la configuration pour les trois réglages : le nom et
    #  l'adresse du site n'étaient pas lus du tout (#1725), et la fiche imprimait
    #  ceux de cette résidence, en dur.
    site = config_site(session, "whatsapp_community_url")
    whatsapp_url = (site.get("whatsapp_community_url") or "").strip() or None

    html = generer_fiche_arrivant(
        cs_data={
            "ag_annee": ag.ag_annee if ag else None,
            "ag_date": ag.ag_date.isoformat() if (ag and ag.ag_date) else None,
            "membres": cs_membres,
        },
        syndic_data={
            #  🔴 Le CONTRAT fait foi (#535). C'est le consommateur qui compte le
            #  plus : la fiche arrivant est REMISE aux nouveaux résidents, et ils
            #  n'ont aucun moyen de savoir qu'elle nomme l'ancien syndic.
            "nom_syndic": nom_du_syndic(session),
            "adresse": syndic_info.adresse if syndic_info else "",
            "site_web": syndic_info.site_web if syndic_info else None,
            "membres": syndic_membres,
        },
        site_nom=nom_site(site.get("site_nom")),
        site_url=adresse_du_site(),
        #  L'en-tête de la fiche est bleu marine : le logo du fond sombre.
        logo_png=logo_televerse_png(session, "sombre"),
        whatsapp_url=whatsapp_url,
        #  Éditables par le CS, rendues échappées ; le syndic y est NOMMÉ par le
        #  contrat, comme dans l'encart ci-dessus (#1727).
        #  Dans la langue servie : l'anglais validé par le conseil, sinon le français.
        consignes=consignes_en_html(consignes_lues, nom_du_syndic(session), langue_consignes),
        accueil=consignes_lues.accueil,
        annee=horloge.aujourd_hui().year,
        #  La palette de la copropriété (#2780), lue par `config_site` comme pour
        #  l'annonce de hall.
        palette=site.get(CLE_PALETTE),
        langue=langue,
        langue_consignes=langue_consignes,
        pour_pdf=format == "pdf",
    )
    if format == "pdf":
        from fastapi.responses import Response
        from app.utils.en_tete_fichier import en_tete_fichier
        from app.utils.fiche_arrivant import fiche_en_pdf

        return Response(
            content=fiche_en_pdf(html),
            media_type="application/pdf",
            headers={
                **en_tete_fichier(f"{NOM_DE_LA_FICHE[langue]}.pdf", mode="inline"),
                "Cache-Control": "no-store, must-revalidate",
                "Pragma": "no-cache",
            },
        )
    # Jamais de cache : la fiche est régénérée à chaque appel depuis l'annuaire
    # (membres du CS, syndic, date d'AG). Sans ces en-têtes, un navigateur pouvait
    # garder une copie et afficher une fiche périmée après une modification de
    # l'annuaire — ou après un correctif, ce qui a semé la confusion le 26/07/2026.
    # Le document contient en outre des données personnelles : on évite qu'il
    # traîne dans un cache partagé.
    return HTMLResponse(
        content=html,
        headers={"Cache-Control": "no-store, must-revalidate", "Pragma": "no-cache"},
    )


# ── Les consignes de la fiche, éditables par le conseil syndical (#1727) ────


class _ConsignesSaisies(CorpsRecu):
    """Le corps de l'enregistrement : les rubriques, rien d'autre."""

    consignes: list[Consigne] = Field(min_length=1, max_length=12)
    #  Absente : la phrase d'accueil reste telle qu'elle est (un client d'avant ne l'envoie pas).
    accueil: str | None = Field(default=None, min_length=1, max_length=1000)


@router.get("/consignes-arrivant", response_model=Consignes)
def get_consignes_arrivant(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Les consignes de la résidence — le gabarit tant que rien n'est saisi."""
    return lire_consignes(session)


@router.put("/consignes-arrivant", response_model=Consignes)
def put_consignes_arrivant(
    body: _ConsignesSaisies,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Enregistre les consignes de la résidence. Du texte : la fiche l'échappe."""
    return enregistrer_consignes(session, body.consignes, body.accueil)

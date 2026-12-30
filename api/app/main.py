"""
CoproFirst — Application de gestion de copropriétés
API FastAPI v0.1
"""

import logging as _logging
import os as _os
from contextlib import asynccontextmanager
from datetime import timedelta
from app.utils import horloge, purges_quotidiennes

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.utils.limiter import limiter

#  🔴 SANS CETTE LIGNE, TOUT `logger.info` DE L'APPLICATION DISPARAÎT (05/09/2026).
#
#  Uvicorn ne configure QUE ses propres journaux (`uvicorn`, `uvicorn.access`,
#  `uvicorn.error`). Un `logging.getLogger(__name__)` applicatif remonte au logger
#  RACINE, qui n'a aucun destinataire : Python se rabat alors sur son handler de
#  dernier recours, lequel n'émet qu'à partir de WARNING. Conséquence : tous les
#  `info` du produit — relève des réponses, sauvegardes
#  orphelines, envois d'e-mails — n'étaient écrits NULLE PART.
#
#  On l'a payé deux fois sur le même sujet : #747 a ajouté un battement à la
#  relève des courriels pour répondre à « est-ce que ça tourne ? », puis on l'a
#  fait passer de `debug` à `info` le 05/09 — les deux invisibles. Le défaut
#  n'était pas le niveau choisi, c'était qu'aucun niveau ne sortait.
#
#  ⚠️ `basicConfig` ne touche que le logger racine : les journaux d'uvicorn ont
#  leurs propres handlers et ne se propagent pas, donc rien n'est dupliqué.
_logging.basicConfig(
    level=_os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

_logger = _logging.getLogger("hostachy.api")


from app.utils.reponse_utc import UTCJSONResponse

from app import contexte, contrat, erreurs_globales, intergiciels
from app.routers import (
    auth_montage,
    auth_suppression,
    tickets,
    publications,
    documents,
    lots,
    plan,
    plan_niveaux,
    admin,
    notifications,
    appareils,
    montres,
    ecrans,
    televisions,
    acces,
    calendrier,
    prestataires,
    prestataires_archivage,
    prestataires_metriques,
    compteurs,
    sondages,
    idees,
    avis,
    copropriete,
    copropriete_patrimoine,
    carnet,
    bailleur,
    config,
    diagnostics,
    annonces,
    regles_residence,
    delegations,
    telemetry,
    telemetry_collecte,
    mesure_audience,
    flux,
)
from app.routers import uploads, faq, signalements, annonces_hall, patrimoine
from app.routers import ma_fiche, masquages
from app.routers import equipements, patrimoine_branche, patrimoine_libelle
from app.routers import lectures, manuel, noms
from app.routers import langue  # langue de l'interface et glossaire (#3296)
from app.routers import materiel  # les clés et le matériel de la copropriété (#4362)
from app.utils.materiel import rappels as _rappels_objets
from app.registre import routeur as registre  # le registre des installations (§4.11)
from app.registre import relais as relais_push  # le relais des notifications push (#2494)
from app.registre import relais_signalements  # le relais des signalements (#3734)
from app.installation_commune import routeur as aiguillage  # l'hôte commun (#1894)
from app.installation_commune import fichiers as fichiers_commune  # /uploads/* (#2053)
from app.routers import courriels_affaires
from app.routers import partage
from app.routers import assistant, config_llm, config_logo, config_services, reglement
from app.routers import config_messagerie, config_palette
from app.routers import textes_legaux
from app.routers import suivi_affaires, suivi_affaires_fusions
from app.routers import reporting_renouvellements
from app.routers import points_conseil, points_conseil_validation
from app.demarrage import preparer_les_coproprietes
from app.utils.backup import setup_scheduler
from app.utils.plateforme import NOM_PLATEFORME


@asynccontextmanager
async def lifespan(app: FastAPI):
    #  Données de démarrage, jetons échus, sauvegardes orphelines — dans la base de
    #  CHAQUE copropriété (`app/demarrage.py`, #2053). La création des tables est
    #  gérée par `start.sh` (`utils/preparer_bases`).
    preparer_les_coproprietes()

    scheduler = setup_scheduler()

    #  🏢 CHAQUE TÂCHE TRAVAILLE POUR UNE COPROPRIÉTÉ (#1745, spec §4.6) : elle
    #  s'enregistre enveloppée par `pour_chaque_copropriete`, qui la joue dans le
    #  contexte de chacune, journalise chaque passage et isole l'échec de l'une.
    #  Une tâche de la plateforme se déclare dans `taches.TACHES_DE_LA_PLATEFORME`.

    # Planificateur WhatsApp : fenêtre de rattrapage 18h00 → 21h45 (toutes les
    # 15 min) au lieu d'une tentative unique à 18h00 pile — cf. incident du
    # 24/07/2026 (bridge indisponible à 18h00, message mensuel perdu).
    # La dédup dans whatsapp_scheduler.check_and_send() rend les tentatives
    # répétées sûres (aucun risque de doublon).
    from app.utils.whatsapp_scheduler import check_and_send as _wa_check

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_wa_check, "whatsapp_scheduled"),
        "cron",
        hour="18-21",
        minute="*/15",
        id="whatsapp_scheduled",
    )

    # Agrégation télémétrie : chaque nuit à 2h
    from app.utils.telemetry_aggregation import run_telemetry_aggregation_cron

    scheduler.add_job(
        contexte.pour_chaque_copropriete(run_telemetry_aggregation_cron, "telemetry_aggregation"),
        "cron",
        hour=2,
        minute=0,
        id="telemetry_aggregation",
    )

    #  🔴 LES RATTRAPAGES — et ils ne concernent PLUS que la télémétrie (#876).
    #
    #  Un `cron` d'APScheduler tient ses jobs en MÉMOIRE : un créneau franchi
    #  pendant un arrêt n'est pas rejoué, et le prochain se calcule à partir de
    #  l'instant d'ajout. Le 10/09/2026, un déploiement a redémarré la pile et le
    #  planificateur est reparti à 02:00:13 — treize secondes après le créneau.
    #
    #  ⚠️ Ce commentaire disait déjà, le matin même, que le sujet « ne concerne
    #  pas que la télémétrie » — et le correctif ne couvrait qu'elle. La règle,
    #  la liste des tâches couvertes et surtout le MOTIF des deux qui ne le sont
    #  pas (contrôle santé, WhatsApp) vivent désormais dans `utils/rattrapage.py`,
    #  écrits une seule fois.
    from app.utils.rattrapage import planifier_rattrapages

    planifier_rattrapages(scheduler)

    #  🔴 PRÉCHAUFFAGE DU MANUEL EN PDF (18/09/2026, demandé par Philippe).
    #
    #  Un déploiement qui MODIFIE le manuel change la clé du cache — mémoire et
    #  disque (#1071) — et le premier lecteur d'après payait le rendu complet :
    #  **21,1 s mesurées en production**, contre 0,15 s ensuite. Personne n'a à
    #  attendre cela pour ouvrir un manuel.
    #
    #  Deux déclenchements, et le second n'est pas un luxe : la clé du cache
    #  porte la DATE d'édition, donc le premier lecteur de chaque jour repaierait
    #  les 21 s sans le rendez-vous de 00:05.
    #
    #  ⚠️ En ARRIÈRE-PLAN, jamais dans le démarrage : l'API doit répondre tout de
    #  suite, et le rendu s'exécute de toute façon dans un autre process
    #  (`utils/pdf_rendu`). Un échec ne remonte pas — `prechauffer` ne lève
    #  jamais, il journalise.
    def _prechauffer_manuel() -> None:
        from app.utils.langue import LANGUES
        from app.utils.manuel_pdf import identite_du_manuel, prechauffer

        with contexte.nouvelle_session() as _s:
            identite = identite_du_manuel(_s)
        #  Les deux langues du manuel (#3339) : l'une après l'autre, un rendu à la fois.
        for langue in LANGUES:
            prechauffer(**identite, langue=langue)

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_prechauffer_manuel, "manuel_pdf_prechauffage"),
        "date",
        #  Conscient, donc indépendant du fuseau du planificateur (#1565).
        run_date=horloge.a_paris(horloge.maintenant()) + timedelta(seconds=20),
        id="manuel_pdf_prechauffage",
    )
    scheduler.add_job(
        contexte.pour_chaque_copropriete(_prechauffer_manuel, "manuel_pdf_quotidien"),
        "cron",
        hour=0,
        minute=5,
        id="manuel_pdf_quotidien",
    )

    # Contrôle santé quotidien : WhatsApp, sauvegardes, disque (06h00)
    from app.utils.health_monitor import run_health_check

    scheduler.add_job(
        contexte.pour_chaque_copropriete(run_health_check, "health_check"),
        "cron",
        hour=6,
        minute=0,
        id="health_check",
    )

    #  Réponses par courriel aux tickets (#703). Toutes les 10 minutes : assez
    #  souvent pour qu'une réponse du syndic paraisse « immédiate » dans le fil,
    #  assez rare pour ne pas marteler la boîte IMAP.
    #
    #  ⚠️ `relever()` ne lève jamais — voir sa docstring : une exception ici
    #  tuerait le job pour de bon, et la relève s'arrêterait en silence. Elle
    #  rend un compte, qu'elle journalise.
    #
    #  Rien ne tourne tant que `imap_enabled` n'est pas posé en administration :
    #  la fonction sort immédiatement.
    from app.utils.courriel_boite import relever as _relever_reponses

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_relever_reponses, "courriel_reponses"),
        "interval",
        minutes=10,
        id="courriel_reponses",
    )

    #  La synthèse d'une affaire close (#1643) : la file se vide toutes les 10
    #  minutes, chaque demande attendant 30 min après la clôture. `traiter_file`
    #  ne lève jamais, et laisse une trace à chaque passage.
    from app.utils.synthese_affaire.file import traiter_file as _syntheses

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_syntheses, "synthese_affaires"),
        "interval",
        minutes=10,
        id="synthese_affaires",
    )

    #  📌 Une affaire close perd son épingle 24 h après sa clôture (16/10/2026) :
    #  toutes les heures, l'épingle tombe donc entre 24 et 25 h. Ne lève jamais.
    from app.utils.desepinglage import desepingler_affaires_closes as _desepingler

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_desepingler, "desepinglage_affaires_closes"),
        "interval",
        hours=1,
        id="desepinglage_affaires_closes",
    )

    #  Le compte rendu d'un point CS / Syndic se valide d'office 7 jours après son
    #  envoi aux présents, sauf commentaire (#2042). Toutes les heures : il l'est
    #  donc au plus une heure après l'échéance. Ne lève jamais.
    from app.utils.points_conseil_validation import auto_valider as _auto_valider_cr

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_auto_valider_cr, "validation_points_conseil"),
        "interval",
        hours=1,
        id="validation_points_conseil",
    )

    #  La purge des comptes inactifs (#1580) : chaque jour à 04:30, après la
    #  sauvegarde de la nuit (03:00 par défaut). Elle avertit, puis supprime trente jours plus tard ;
    #  un passage manqué décale d'un jour, dans le sens de la conservation.
    #  `purger_comptes_inactifs` ne lève jamais et laisse une trace à chaque passage.
    from app.utils.purge_comptes.tache import purger_comptes_inactifs as _purge_comptes

    scheduler.add_job(
        contexte.pour_chaque_copropriete(_purge_comptes, "purge_comptes_inactifs"),
        "cron",
        hour=4,
        minute=30,
        id="purge_comptes_inactifs",
    )

    from app.utils import (
        effacement_non_rattaches,
        fin_de_bail,
        purge_arrivees,
        purge_historique_bail,
        purge_ventes,
    )

    fin_de_bail.enregistrer(scheduler)  # chaque heure à :10, les sorties de la veille (#4132)
    purge_historique_bail.enregistrer(scheduler)  # 04:44, trois ans après la fin du bail (#3974)
    purge_ventes.enregistrer(scheduler)  # 04:47, deux ans après la vente d'un lot (#4129)
    purge_arrivees.enregistrer(scheduler)  # 04:49, deux ans après la réponse (#4130)
    effacement_non_rattaches.enregistrer(scheduler)  # 05:20, le relevé puis l'effacement
    from app.utils.depart_compte import tache as _depart_compte

    _depart_compte.enregistrer(scheduler)  # 08:20, les comptes des personnes parties (#4132)
    from app.utils.purge_notifications import enregistrer as _purge_notifications

    _purge_notifications(scheduler)  # 04:38, les notifications lues de plus d'un an (#2535)
    purges_quotidiennes.enregistrer(scheduler)  # 04:52, les durées annoncées (#4107)
    _rappels_objets.enregistrer(scheduler)  # 09:05, clés et matériel non rendus (#4362)
    from app.utils.effacements import enregistrer as _rejeu_effacements

    _rejeu_effacements(scheduler)  # 60 s après le démarrage : le pair qui prend la main (#3878)
    from app.utils.conservation_application import enregistrer as _conservation_affaires

    _conservation_affaires(scheduler)  # 04:45, après la purge des comptes (#2014)
    from app.utils.question_reglement.transcription import enregistrer as _transcription_pv

    _transcription_pv(scheduler)  # 05:15, les PV d'AG récents à relire (29/10/2026)
    from app.utils.canari_ia import enregistrer as _canari_ia

    _canari_ia(scheduler)  # 05:40, un courriel piégé par la porte de la relève (#2369)
    from app.utils.remontees_bug.file import enregistrer as _remontees_bug

    _remontees_bug(scheduler)  # toutes les 10 min, les bugs remontés à l'éditeur

    #  🔴 Ce qui tourne VRAIMENT est comparé à ce qui est déclaré (#1047). Un
    #  `add_job` supprimé par mégarde — refactor, fusion, condition mal placée —
    #  laissait jusqu'ici l'application démarrer normalement : la sauvegarde ne se
    #  faisait plus, et on l'apprenait le jour d'une restauration.
    #
    #  L'analyse statique de la CI ne suffit pas : elle voit l'appel dans le code,
    #  pas le fait qu'une condition l'ait sauté. Ce contrôle-ci lit le scheduler.
    from app.utils.taches import (
        enregistrer_taches_de_la_plateforme,
        retirer_hors_demo,
        verifier_taches_enregistrees,
    )

    enregistrer_taches_de_la_plateforme(scheduler)  # disque, registre, bail (`utils/taches`)
    retirer_hors_demo(scheduler)  # la démo publique : rien ne part, rien ne se purge (#1902)
    verifier_taches_enregistrees(scheduler, _logging.getLogger("taches"))

    yield
    # Nettoyage à l'arrêt
    scheduler.shutdown()


import os as _os

_enable_docs = _os.getenv("ENABLE_API_DOCS", "false").lower() == "true"

app = FastAPI(
    title=f"{NOM_PLATEFORME} API",
    description="API de gestion de copropriétés",
    #  La version du CONTRAT, pas celle de l'application : `app/contrat` (#2456).
    version=contrat.VERSION_CONTRAT,
    generate_unique_id_function=contrat.identifiant_operation,
    lifespan=lifespan,
    default_response_class=UTCJSONResponse,
    docs_url="/docs" if _enable_docs else None,
    redoc_url="/redoc" if _enable_docs else None,
    #  ⚠️ Le SCHÉMA aussi, pas seulement les deux pages qui l'affichent.
    #  Jusqu'au 08/08/2026 seuls `docs_url` et `redoc_url` étaient fermés :
    #  `openapi_url` gardait sa valeur par défaut, et `/api/openapi.json`
    #  répondait 200 en production. Le document rend l'intégralité de la surface
    #  — 279 routes, leurs paramètres, et tous les modèles avec leurs noms de
    #  champs. Ce n'est pas une ouverture d'accès : les autorisations restaient
    #  intactes. C'est une divulgation de surface d'attaque, qui épargne à un
    #  attaquant tout le travail d'énumération.
    #
    #  Le défaut n'était pas dans le réglage mais dans sa PORTÉE : son nom
    #  (`ENABLE_API_DOCS`) promettait de fermer la documentation, il n'en fermait
    #  que l'affichage. Un réglage doit couvrir tout ce que son nom annonce.
    openapi_url="/openapi.json" if _enable_docs else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, erreurs_globales.trop_de_requetes)
app.add_middleware(SlowAPIMiddleware)


# ── Gestionnaires d'erreurs globaux : `app/erreurs_globales.py` (#1901) ──────────
erreurs_globales.installer(app)


#  CORS, contexte de la copropriété, gardes démo et suspension, plafond du mode
#  limité : `app/intergiciels.py` (l'ordre y est écrit et expliqué).
intergiciels.installer(app)

# Routeurs
auth_montage.installer(app)  # tout le préfixe `/auth`, passkeys comprises (#3775)
app.include_router(lots.router)
app.include_router(ma_fiche.router)  # la fiche de chacun, lue par lui-même (#4026)
app.include_router(plan.router)  # le plan des lots (#3930)
app.include_router(plan_niveaux.router)  # ses niveaux et leurs zones (#3931)
app.include_router(tickets.router)
app.include_router(partage.router)  # 🔗 → courriel (#1357)
app.include_router(publications.router)
app.include_router(documents.router)
app.include_router(admin.router)
app.include_router(notifications.router)
app.include_router(appareils.router)  # 📱 notifications push (#2493)
app.include_router(montres.router)  # ⌚ jeton d'une montre, cloche seule (#2771)
app.include_router(televisions.router)  # 📺 la TV d'un compte, appairée par le profil (#3182)
app.include_router(ecrans.router)  # 📺 écran de hall, affiches de son périmètre (#2770)
app.include_router(acces.router)
#  Le calendrier ne fait plus que rediriger ses anciens liens : ses événements sont des affaires (#1092).
app.include_router(calendrier.router)
app.include_router(prestataires.router)
#  Les relevés de compteurs, sortis de `prestataires.py` (29/08/2026) : mêmes chemins.
app.include_router(compteurs.router)
#  Le geste 📦 des prestataires et des contrats (#1538), même préfixe aussi.
app.include_router(prestataires_archivage.router)
#  Les métriques des affaires d'un prestataire (#1646), même préfixe.
app.include_router(prestataires_metriques.router)
#  Les routeurs sans particularité de montage (aucun chemin commun) : un `include_router` chacun.
_SANS_PARTICULARITE = (sondages, idees, avis, annonces, annonces_hall, courriels_affaires, langue)
_AUTRES = (manuel, noms, auth_suppression, uploads, faq, bailleur, materiel)
for _routeur in (*_SANS_PARTICULARITE, *_AUTRES):
    app.include_router(_routeur.router)
app.include_router(copropriete.router)
#  Les bâtiments et les lots — extraits le 22/09/2026 (modularité, rang 1). Même
#  préfixe `/copropriete`, donc mêmes URL publiques (cf. son en-tête).
app.include_router(copropriete_patrimoine.router)
#  Le carnet d'entretien : une VUE sur les contrats, les interventions et les
#  tickets clos. Router à part parce que `copropriete.py` était à 478 lignes.
app.include_router(carnet.router)
app.include_router(config.router)
#  Même préfixe `/config` : l'assistant IA de l'administration (#984).
app.include_router(config_llm.router)
app.include_router(config_messagerie.router)  # même préfixe : essais SMTP et IMAP (#3500)
app.include_router(config_services.router)
app.include_router(config_logo.router)
app.include_router(config_palette.router)
app.include_router(textes_legaux.router)
app.include_router(diagnostics.router)
app.include_router(regles_residence.router)
app.include_router(delegations.router)
app.include_router(telemetry.router)
app.include_router(mesure_audience.router)
app.include_router(telemetry_collecte.router)
app.include_router(flux.router)
app.include_router(signalements.router)
app.include_router(masquages.router)
app.include_router(patrimoine.router)
app.include_router(patrimoine_branche.router)
app.include_router(patrimoine_libelle.router)  # nommer une sélection (#3528)
app.include_router(equipements.router)
#  L'assistant IA des formulaires (#985) : retravailler une description.
app.include_router(assistant.router)
app.include_router(reglement.router)
app.include_router(suivi_affaires.router)
app.include_router(suivi_affaires_fusions.router)
#  Reporting › Renouvellements : le relevé servi au site et à l'app iOS (#2525).
app.include_router(reporting_renouvellements.router)
app.include_router(points_conseil.router)
app.include_router(lectures.router)
app.include_router(points_conseil_validation.router)
app.include_router(registre.router)
app.include_router(relais_push.router)
app.include_router(relais_signalements.router)
app.include_router(aiguillage.router)
app.include_router(fichiers_commune.router)  # 404 hors d'une installation commune

# Fichiers téléversés : l'API ne les sert PAS (#2158).
#  Caddy sert `/uploads/*` après `forward_auth` (installation propre), la route
#  `fichiers_commune` les sert sur une installation commune. Un montage
#  `StaticFiles` vivait ici « pour le développement local » — que Vite ne relaie
#  pas (`/api` seul) — et répondait 200 à un `HEAD /api/uploads/prive/…` sans
#  session : la route de fichiers ne déclare que GET, et le HEAD retombait sur le
#  montage. Le GET n'était refusé que par l'ordre des routes.
#  La racine du stockage (`utils/stockage`, #1748) est créée au démarrage, jamais
#  par un chemin figé : un `mkdir` absolu rendait `app.main` inimportable hors
#  conteneur (tests/test_demarrage.py).
from app.utils.stockage import creer_les_racines  # noqa: E402

creer_les_racines()  # chaque copropriété servie, commune comprise (#3108)


@app.get("/health", tags=["system"])
def health():
    """Health check : vérifie aussi la disponibilité de la DB.

    Retourne 503 si la DB est inaccessible. C'est la sonde sur laquelle quatre
    scripts d'exploitation décident — `bascule.sh`, `boot-role-guard.sh`,
    `health-watch.sh` et `check-reliability.sh` interrogent tous `/api/health` —
    donc **un 200 ici autorise un basculement de production**.
    (La docstring nommait `check-stack.sh`, supprimé le 20/09/2026 : elle
    désignait le seul appelant qui ne décidait de rien.)
    """
    from app.utils import etat_base

    #  Installation commune : une question sur la PLATEFORME, sans copropriété servie
    #  (#2053). 503 seulement si AUCUNE base n'est servable — la mise à jour nocturne revient
    #  alors en arrière ; une seule en panne se dit « degrade », et son hôte reçoit 503.
    etat = etat_base.etat()
    if etat == etat_base.INDISPONIBLE:
        return JSONResponse(
            status_code=503,
            content={"status": etat, "detail": "Base de données indisponible"},
        )
    return {"status": etat, "version": contrat.VERSION_CONTRAT}

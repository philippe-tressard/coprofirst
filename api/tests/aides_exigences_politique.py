"""Ce que la politique de confidentialité doit nommer, capacité par capacité (#1034).

La table de `test_politique_confidentialite_couvre_le_code.py`, qui dit pourquoi elle
existe et ce qu'elle ne mesure pas. Elle vit à part depuis #3775 : une entrée par
capacité qui collecte ou transmet une donnée, et le fichier du contrôle était au plafond
de modularité. Une capacité neuve s'ajoute ICI, dans le lot qui l'écrit.
"""

#: (libellé, déclencheur dans le code, mots-clés dont AU MOINS UN doit figurer)
#:
#: Le déclencheur est ce qui rend la mention **obligatoire** : tant qu'il est
#: présent dans le code, le texte doit en parler. Le jour où une capacité
#: disparaît, son entrée peut partir — et le dernier test le signale.
EXIGENCES = [
    (
        #  #2075 : un avis consenti peut paraître sur le site de présentation.
        "la publication d'un avis sur le site de présentation",
        ("models/avis.py", "consentement_publication"),
        ("avis sur l'application",),
    ),
    (
        "la télémétrie d'usage, nominative",
        ("models/telemetrie.py", "user_id"),
        ("télémétrie", "telemetrie", "mesure d'audience", "audience"),
    ),
    (
        #  14/11/2026 : chaque page vue garde l'accès utilisé — site ou application.
        "le canal d'accès joint à la page vue",
        ("models/telemetrie.py", "canal: str"),
        ("accès utilisé",),
    ),
    (
        #  17/11/2026 (#2774) : et la classe de l'appareil, sous le canal.
        "la classe d'appareil jointe à la page vue",
        ("models/telemetrie.py", "appareil: Optional[str]"),
        ("type d'appareil",),
    ),
    (
        "les photos téléversées",
        ("models/core.py", "photo_url"),
        ("photo", "image"),
    ),
    (
        #  24/12/2026 (#3856) : une plaque peut s'y lire ; qui les voit et jusqu'à quand.
        "les photos des sous-sols et de leurs places",
        ("models/plan.py", "photos_urls"),
        ("photos des sous-sols",),
    ),
    (
        "les objets d'accès rattachés à une personne",
        ("models/acces.py", "user_id"),
        ("badge", "vigik", "télécommande", "telecommande"),
    ),
    (
        "le relais vers un groupe de messagerie",
        ("utils/whatsapp.py", "def envoyer"),
        ("whatsapp", "messagerie instantanée", "groupe de discussion"),
    ),
    (
        "l'envoi de contenus à un service de modèle de langage",
        ("utils/llm_fournisseurs.py", "class "),
        #  ⚠️ PAS « IA » seul : les deux lettres figurent dans
        #  « intermédiaire », que le texte contient déjà — le contrôle passait
        #  au vert sur une capacité non mentionnée. Un mot-clé de deux lettres
        #  n'est pas un mot-clé, c'est une coïncidence.
        ("modèle de langage", "intelligence artificielle", "assistant ia"),
    ),
    (
        #  #1322 : la SEULE transmission sans geste. Le texte disait « rien ne l'est
        #  automatiquement » — voir aussi le test qui refuse cette phrase.
        "la mise en forme automatique des réponses reçues par courriel",
        ("utils/reponse_courriel.py", "def mettre_en_forme"),
        ("réponse reçue par courriel",),
    ),
    (
        #  #1643 : la SECONDE transmission sans geste — le fil d'une affaire close.
        "la synthèse automatique d'un dossier clos",
        ("utils/synthese_affaire/production.py", "async def produire"),
        ("synthèse d'un dossier clos",),
    ),
    (
        #  #2218 : le texte du règlement part aussi pour lire l'état descriptif.
        "la lecture de l'état descriptif du règlement par l'assistant",
        ("utils/etat_descriptif_ia.py", "async def lire_le_reglement"),
        ("lire l'état descriptif",),
    ),
    (
        #  29/10/2026 : un PV d'AG part entier pour être transcrit, et les décisions
        #  validées partent avec le règlement à chaque question.
        "la transcription d'un procès-verbal d'AG par l'assistant",
        ("utils/question_reglement/transcription.py", "async def remplir"),
        ("transcrire un procès-verbal",),
    ),
    (
        #  14/12/2026 : l'administration saisit les noms des personnes citées dans les
        #  actes, pour qu'une citation ne les montre qu'à elle.
        "les noms protégés que l'administration déclare",
        ("utils/question_reglement/noms_declares.py", "def enregistrer_noms_proteges"),
        ("noms protégés",),
    ),
    (
        #  19/12/2026 (#3736) : un dossier Bug part vers le dépôt privé de l'éditeur,
        #  hébergé par GitHub.
        "la remontée des bugs à l'éditeur",
        ("utils/remontees_bug/github.py", "def ouvrir_ticket"),
        ("github",),
    ),
    (
        #  20/12/2026 (#3732) : les réponses de l'auteur aux questions de l'éditeur partent
        #  vers le même dépôt.
        "les réponses de l'auteur relayées à l'éditeur",
        ("utils/remontees_bug/github.py", "def commenter"),
        ("les réponses que vous y écrivez",),
    ),
    (
        #  21/12/2026 (#3735) : les images d'un dossier Bug partent à l'assistant du site pour
        #  être décrites ; seule la description part chez l'éditeur.
        "la description des images d'un dossier Bug par l'assistant",
        ("utils/remontees_bug/captures.py", "def decrire"),
        ("images jointes à un dossier",),
    ),
    (
        #  20/12/2026 (#3775) : une passkey ajoutée garde sa clé publique, son nom et la
        #  date de son dernier usage — et la puce dit que l'empreinte reste sur l'appareil.
        "les passkeys ajoutées à un compte",
        ("models/passkeys.py", "cle_publique"),
        ("passkey",),
    ),
    (
        #  25/12/2026 (#4073) : l'accès d'une montre, en service depuis v3.108, n'était dit
        #  nulle part. Une exigence par table : l'une ne couvre pas l'autre.
        "l'accès donné à une montre",
        ("models/jetons.py", "class JetonMontre"),
        ("la montre lit vos notifications",),
    ),
    (
        "l'accès donné à une télévision",
        ("models/ecrans.py", "class Television"),
        ("la télévision lit vos notifications",),
    ),
    (
        #  25/12/2026 (#3775) : Google ou Apple apprend la connexion, et le site garde le lien.
        "la connexion par un compte Google ou Apple",
        ("models/identites.py", "sujet: str"),
        ("connexion par google ou apple",),
    ),
    (
        "l'acheminement des courriels par un tiers",
        ("utils/smtp.py", "def "),
        #  ⚠️ Pas « courriel » ni « e-mail » seuls : le texte les emploie déjà
        #  pour les envois transactionnels. Ce qui doit être nommé ici, c'est le
        #  TIERS qui les achemine — ou la place laissée à l'instance pour le
        #  nommer.
        ("acheminement", "sous-traitant", "prestataire technique"),
    ),
    (
        "l'historique des envois de courriels",
        ("models/exploitation.py", "class HistoriqueEmail"),
        ("historique des envois", "journal des envois", "courriels envoyés"),
    ),
    (
        #  #1447 : l'adresse de l'expéditeur de chaque message relevé.
        "le journal des réponses reçues par courriel",
        ("models/courriel.py", "class CourrielReleve"),
        ("journal des réponses reçues",),
    ),
    (
        #  29/09/2026 : un fil transféré par le conseil devient une affaire, avec
        #  le nom, l'adresse et le texte de personnes qui n'ont rien envoyé au site.
        "le versement des courriels transférés par le conseil",
        ("utils/courriel_transfert.py", "def verser"),
        ("courriels transférés",),
    ),
    (
        #  #1631 : comptées sans compte, mais collectées dans le navigateur.
        "les erreurs vues dans le navigateur",
        ("utils/erreurs_navigateur.py", "def enregistrer_erreur"),
        ("erreurs techniques",),
    ),
    (
        #  #1632 : mesurées sans compte, mais dans le navigateur de chacun.
        "les durées d'affichage mesurées dans le navigateur",
        ("utils/mesures_affichage.py", "def enregistrer_mesure"),
        ("durées d'affichage",),
    ),
    (
        #  #1585 : une boîte hébergée chez un tiers, relevée par l'application.
        "la relève d'une boîte de réception chez un service de messagerie",
        ("utils/courriel_boite.py", "imaplib"),
        ("réception des courriels",),
    ),
    (
        #  #1634 : le canal de la notification, joint à la vue rattachée au compte.
        "la notification qui amène sur le site",
        ("utils/arrivees_notification.py", "def etiqueter_lien"),
        ("notification qui vous amène",),
    ),
    (
        #  #1633 : comptés sans compte, mais dans le navigateur de chacun.
        "les ouvertures et envois des formulaires",
        ("utils/gestes_formulaire.py", "def enregistrer_ouverture"),
        ("formulaires ouverts et envoyés",),
    ),
    (
        #  #1629 : un jour par compte, pour dire qui ne vient plus.
        "le jour de la dernière visite d'un compte",
        ("models/telemetrie.py", "class DerniereVisite"),
        ("jour de votre dernière visite",),
    ),
    (
        #  #4129 : le nom de l'acheteur sans compte, noté par le conseil.
        "l'acheteur d'un lot, noté par le conseil",
        ("models/ventes.py", "class VentePartie"),
        ("vente d'un lot",),
    ),
    (
        #  #4130 : l'ancien copropriétaire n'a peut-être pas de compte, et n'a rien demandé.
        "l'ancien copropriétaire, nommé par l'acheteur qui s'inscrit",
        ("models/arrivees.py", "class ArriveeDeclaree"),
        ("ancien copropriétaire",),
    ),
    (
        #  #1580 : l'identifiant du compte dans chaque ligne du journal de sécurité.
        "le journal de sécurité",
        ("utils/journal_securite.py", "def journaliser_securite"),
        ("journal de sécurité",),
    ),
    (
        #  #1580 : « durée de la relation + 2 ans » sans purge était une durée
        #  fictive (`standards/14` §1). La durée des comptes est liée à la
        #  fonction qui l'applique : si elle disparaît, la phrase doit partir.
        "la durée de conservation des comptes, appliquée par la purge des inactifs",
        ("utils/purge_comptes/tache.py", "def purger_comptes_inactifs"),
        ("sans connexion",),
    ),
    (
        #  #2495 : le jeton d'un téléphone part au relais, puis chez Apple, quand les
        #  notifications sur téléphone sont actives (spec `notifications-push.md` §5).
        "les notifications sur téléphone, transmises à Apple",
        ("models/appareils.py", "jeton"),
        ("service de notifications d'Apple",),
    ),
    (
        #  #2789 : le jeton d'un téléphone Android part chez Google (FCM HTTP v1) dès que le
        #  transport existe ; la politique doit le nommer.
        "les notifications sur téléphone Android, transmises à Google",
        ("utils/push/fcm.py", "class TransportFcm"),
        ("firebase cloud messaging",),
    ),
    (
        #  #2535 : la purge des notifications lues annonce sa durée.
        "la durée de conservation des notifications, appliquée par leur purge",
        ("utils/purge_notifications.py", "def purger_notifications_lues"),
        ("notification lue",),
    ),
    (
        #  #3974 : l'historique des baux annonce sa durée.
        "la durée de conservation de l'historique des baux, appliquée par sa purge",
        ("utils/purge_historique_bail.py", "CONSERVATION_ANS"),
        ("historique des baux", "trois ans après la fin du bail"),
    ),
    (
        #  #3803 : les réponses du syndic aux relances, déclarées avec leur durée.
        "la durée de conservation des réponses aux relances, appliquée par leur purge",
        ("utils/conservation_donnees.py", "CONSERVATION_RELANCES_JOURS"),
        ("réponses du syndic aux relances",),
    ),
    (
        #  #3803 : le nom et l'adresse du premier auteur d'un courriel versé.
        "l'effacement de l'auteur d'un courriel versé",
        ("utils/conservation_donnees.py", "CONSERVATION_VERSEMENTS_JOURS"),
        ("premier auteur",),
    ),
    (
        #  #3803 : le motif et la délégation, après sa fin.
        "la durée de conservation des délégations terminées",
        ("utils/conservation_donnees.py", "CONSERVATION_DELEGATIONS_JOURS"),
        ("délégations à un aidant",),
    ),
    (
        #  #3803 : le contact des présents, effacé à la validation du compte rendu.
        "l'effacement du contact des présents à un point du conseil",
        ("utils/conservation_donnees.py", "def effacer_contact_des_presents"),
        ("effacés dès sa validation",),
    ),
    (
        #  #3803 : les noms des tableaux importés, effacés après deux ans.
        "la durée de conservation des noms importés",
        ("utils/conservation_donnees.py", "CONSERVATION_NOMS_IMPORT_JOURS"),
        ("noms des tableaux importés",),
    ),
    (
        #  #3799 : l'éditeur fait trier les signalements reçus par un modèle d'Anthropic
        #  (`claude -p`), à blanc compris. Le déclencheur vit hors d'`app/`, sous `api/`.
        "le tri des signalements par le robot de l'éditeur, chez Anthropic",
        ("../scripts/trier_signalement.py", "ANTHROPIC_API_KEY"),
        ("anthropic",),
    ),
    (
        #  #3735, palier 2 : le correcteur et le relecteur passent par la même commande, chez
        #  Anthropic ; leur script la porte, la mention reste exigée tant qu'il existe.
        "la correction des signalements par le robot de l'éditeur, chez Anthropic",
        ("../scripts/corriger_signalement.py", "robot.juger"),
        ("anthropic",),
    ),
    (
        #  #3804 : un point du conseil garde les coordonnées de ses intervenants extérieurs.
        "les intervenants extérieurs présents à un point du conseil",
        ("models/points_conseil.py", "class PresentPoint"),
        ("intervenants extérieurs",),
    ),
    (
        #  #3806 : le chiffrement se termine chez le relais (Cloudflare Tunnel) ; le gabarit
        #  demande de dire ce qu'un tel relais voit. Le déclencheur est le `Caddyfile` du dépôt.
        "un relais qui termine le chiffrement des connexions",
        ("../../Caddyfile", "TLS géré par Cloudflare"),
        ("termine le chiffrement",),
    ),
    (
        #  #4362 : qui a la tondeuse, la clé du local, et jusqu'à quand.
        "qui a une clé ou un matériel de la copropriété",
        ("models/materiel.py", "class DetentionObjet"),
        ("une clé ou un matériel de la copropriété",),
    ),
    (
        #  #4370 : ce qu'une demande de badge garde, et ce que le syndic en reçoit.
        "le suivi d'une demande de badge",
        ("models/demandes_acces.py", "class EtapeDemandeAcces"),
        ("qui a fait chaque étape et quand", "le syndic reçoit le nom du propriétaire"),
    ),
]

#: #3801 : CHAQUE usage de l'assistant (`utils/llm_usages.USAGES`) a sa mention dans la
#: politique — un usage neuf ne se livre plus sans elle. Code de l'usage → passage attendu.
MENTIONS_PAR_USAGE = {
    "synthese_contrat": "synthèse d'un contrat",
    "description": "reformulation",
    "reponse_courriel": "réponse reçue par courriel",
    "synthese_affaire": "synthèse d'un dossier clos",
    "question_reglement": "question au règlement de copropriété",
    "synthese_affaires_en_cours": "résumer les dossiers en cours",
    "fusion_affaires": "fusion de dossiers",
    "lecture_etat_descriptif": "lire l'état descriptif",
    "transcription_pv_ag": "transcrire un procès-verbal",
    "description_captures_bug": "images jointes à un dossier",
}

#: Les usages qui ne transmettent AUCUNE donnée de personne, et pourquoi (21/12/2026).
USAGES_SANS_MENTION = {
    #  le nom d'un modèle et la grille de prix publique de son fournisseur, rien d'autre.
    "tarif_modele": "nom du modèle et grille publique du fournisseur",
}

__all__ = ["EXIGENCES", "MENTIONS_PAR_USAGE", "USAGES_SANS_MENTION"]

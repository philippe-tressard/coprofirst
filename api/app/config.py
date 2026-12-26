import os
from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings

_INSECURE_KEY_DEFAULTS = {
    "dev-secret-key-change-in-production",
    "changez-cette-valeur-secrete-en-production-min-32-chars",
}


def defaut_du_secret(valeur: str, nom: str) -> str | None:
    """Ce qui manque à un secret de signature, ou `None` s'il convient — écrit une fois.

    `SECRET_KEY` de l'installation, et celui de chaque copropriété d'une installation
    commune (`installation_commune/declaration.py`, #1894). Le message nomme le
    réglage, jamais sa valeur.
    """
    if valeur in _INSECURE_KEY_DEFAULTS:
        return (
            f"{nom} n'est pas configuré. Définissez une valeur aléatoire "
            "d'au moins 32 caractères dans votre fichier .env."
        )
    if len(valeur) < 32:
        return f"{nom} doit faire au moins 32 caractères."
    return None


class Settings(BaseSettings):
    # Identité du nœud — lue dans `.env` (`env_file`) ; le front la reçoit à
    # l'exécution sous `PUBLIC_INSTANCE_ID` pour afficher « RPi1 » au pied de
    # page (#1758). L'API l'ignorait, si bien qu'elle ne pouvait pas
    # dire sur quel nœud elle exécutait ses propres tâches (sauvegarde, maintenance
    # déclenchée à la main) : la colonne « Nœud » restait vide. Vide en local.
    instance_id: str = ""

    # Rôle de l'installation dans la distribution (#1761) : `reference` ou
    # `replique`. Lu par `utils/installation.role_installation` et nulle part
    # ailleurs ; vide ou mal écrit, l'installation se dit « Inconnu ».
    role_installation: str = ""
    # Le commit de l'image, posé à la construction (`GIT_HASH`, api/Dockerfile).
    git_hash: str = ""
    # La DÉMO PUBLIQUE de CoproFirst (spec `mode-demo.md`, #1901) : `oui` ferme les
    # gestes du registre `utils/demo.GESTES_FERMES`. Lu par `utils/demo.est_demo` et
    # nulle part ailleurs ; vide ou mal écrit, l'installation n'est pas une démo.
    mode_demo: str = ""
    # L'ÉDITEUR et l'adresse de CONTACT de la démo, dans ses textes légaux (#1907) :
    # le dépôt public ne nomme personne. Lus par `app/demo/legal.py` et nulle part
    # ailleurs ; sans éditeur, la démo se déclare éditée à titre non professionnel.
    demo_editeur: str = ""
    demo_contact: str = ""
    # Les mots de passe FIXES des deux comptes techniques de la démo (#1932, #1985) :
    # l'administrateur (publiable par l'auteur) et l'opérateur (SECRET, jamais publié) ;
    # vide → aléatoire, journalisé par la remise à zéro. Lus par `app/demo/administrateur.py`.
    demo_admin_mot_de_passe: str = ""
    demo_operateur_mot_de_passe: str = ""
    # La version promue qu'une RÉPLIQUE installe (`deploiement/standard`, même `.env`) ;
    # vide chez la référence. Lue par `utils/installation.version_logicielle`.
    coprofirst_version: str = ""
    # La release de l'IMAGE (`front/package.json`), posée au build (`api/Dockerfile`,
    # #2833) ; vide hors de la CI et du build d'un nœud. Lue par `version_logicielle`.
    version_image: str = ""

    # Le REGISTRE DES INSTALLATIONS, tenu par la référence seule (spec §4.11, R1 #1877) :
    # sa base, DISTINCTE de celle de la résidence, et le nom DÉDIÉ sous lequel il
    # répond. Vides → registre éteint (`app/registre/base.registre_actif`), et
    # c'est l'état de toute réplique. Lus là-bas et nulle part ailleurs.
    plateforme_database_url: str = ""
    hote_registre: str = ""

    # L'adresse de l'OPÉRATEUR de l'installation (#1814, arbitré le 13/10/2026) : le
    # destinataire des alertes de la PLATEFORME (le disque du serveur), qui ne lisent
    # aucune base de copropriété (D5). Une coordonnée de l'installation, pas d'une
    # copropriété ; elle part par le SMTP de l'installation (`MAIL_*`). Lue par
    # `utils/sante_plateforme` et nulle part ailleurs ; vide → l'alerte se journalise.
    courriel_operateur: str = ""
    # Et l'adresse qui les EXPÉDIE : celle de l'installation, pas celle d'une
    # copropriété (`MAIL_FROM` en est une, D6). Vide → l'alerte se journalise.
    mail_from_plateforme: str = ""

    # L'IDENTITÉ PUBLIQUE de l'opérateur et de son hébergeur (#2065) : les textes
    # légaux de CHAQUE copropriété servie les nomment — l'opérateur est leur
    # sous-traitant (RGPD art. 28), l'hébergeur celui que la LCEN impose de citer.
    # Des réglages de l'installation, pas d'une copropriété (D5). Lus par
    # `utils/textes_legaux/identite` et nulle part ailleurs ; vides → « À RENSEIGNER ».
    operateur_nom: str = ""
    operateur_adresse: str = ""
    operateur_contact: str = ""
    hebergeur: str = ""
    hebergeur_pays: str = ""

    # La clé qui SIGNE les baux (R2 #1878, D19) — chez la référence SEULE : 32 octets
    # bruts en base64, créée sur l'actif par `scripts/exploitation/creer-cle-baux.sh`
    # et posée dans le `.env` des deux nœuds. La seule pièce secrète du registre :
    # jamais dans le code, jamais sur le poste. Vide → aucun bail n'est délivré.
    cle_signature_baux: str = ""
    # Le COMPTE DE SERVICE du projet Firebase de CoproFirst (#2789) — chez la référence
    # SEULE, comme la clé des baux : le fichier JSON de Google en base64, sur une ligne,
    # posé dans le `.env` des deux nœuds par `scripts/exploitation/poser-secret-push.sh`.
    # Lu par `utils/push/relais` et nulle part ailleurs. Vide → aucun téléphone Android
    # n'est averti (le relais refuse, la cloche reste).
    fcm_compte_service: str = ""
    # La CLÉ `.p8` d'Apple qui signe les envois APNs (#2494), chez la référence SEULE :
    # le fichier `AuthKey_<id>.p8` en base64 sur une ligne, et son identifiant (le `<id>`),
    # posés par `scripts/exploitation/poser-secret-push.sh`. Lus par `utils/push/relais`
    # seulement. Vides → aucun iPhone n'est averti (le relais refuse, la cloche reste).
    apns_cle: str = ""
    apns_id_cle: str = ""
    # La CONNEXION par Google et par Apple (#3775), pour toute installation : les identifiants
    # de l'éditeur, posés dans le `.env` de l'installation — jamais dans le dépôt ni en base.
    # Google : le client OAuth (« application Web ») et son secret. Apple : l'identifiant du
    # service (Services ID), la clé `.p8` de « Sign in with Apple » en base64 sur une ligne,
    # et l'identifiant de cette clé. Lus par `auth/oidc` et nulle part ailleurs. Un réglage
    # manquant → le fournisseur n'est pas proposé. L'adresse de retour à déclarer chez eux :
    # `<ORIGIN>/api/plateforme/identites/retour`.
    google_client_id: str = ""
    google_client_secret: str = ""
    apple_client_id: str = ""
    apple_id_cle: str = ""
    apple_cle: str = ""
    # La GitHub App « CoproFirst Signalements » qui ouvre les tickets des bugs remontés
    # (spec `remontee-bugs.md`), chez la référence SEULE, dans le `.env` des deux nœuds :
    # son identifiant, celui de son installation sur le dépôt privé, et sa clé privée (le
    # `.pem` en base64, sur une ligne). Lus par `utils/remontees_bug/github` seulement.
    # Vides → aucun ticket ne s'ouvre ; la file garde les bugs, le courriel au gestionnaire part.
    remontee_github_app_id: str = ""
    remontee_github_installation_id: str = ""
    remontee_github_cle: str = ""

    # CÔTÉ INSTALLATION (R2 #1878) : où joindre le registre de la référence (son nom
    # dédié, D17), où ranger la clé et l'état d'inscription de CETTE installation —
    # le volume `app_data`, jamais une image ni une base de copropriété —, et le mode
    # ESSAI (CI, tests, poste), qui n'appelle jamais la référence. Lus par
    # `app/inscription/` et nulle part ailleurs.
    registre_url: str = "https://registre.coprofirst.fr"
    installation_dir: str = "/app/data/installation"
    installation_essai: bool = False
    # Le RETOUR AU CONSTAT (R6 #1882) : vrai, le plafond de 5 comptes actifs du mode
    # limité et la lecture seule d'une installation suspendue ne s'appliquent plus —
    # l'état se calcule et s'affiche seulement, comme avant R6. Une soupape contre un
    # faux positif, sans nouvelle image : `.env`, puis l'API recréée. Les services
    # restent ceux du bail (#1947). Lu par `app/inscription/regime.py` seul.
    registre_constat: bool = False
    # Le REJEU DES EFFACEMENTS (#3878, `utils/effacements`) : vrai, le nœud qui prend la
    # main efface de son volume les fichiers effacés sur l'autre ; faux (défaut), il les
    # compte seulement. Un effacement sans témoin s'arme sur l'accord écrit de
    # l'administrateur : `.env`, puis l'API recréée. Lu par `utils/effacements` seul.
    rejeu_effacements: bool = False

    # Le cache du manuel PDF (`utils/manuel_pdf_cache`) : dans le volume `app_data`,
    # jamais sous `uploads`, servi en statique. Vide : pas de cache (les tests).
    cache_manuel_dir: str = "/app/data/cache-manuel-pdf"

    # Le REGISTRE des hôtes de la copropriété (#1751, P2-9) : le nom de
    # l'`ORIGIN` — le même `.env` que le front —, plus ceux qu'on déclare ici,
    # séparés par des virgules. Lus par `app/contexte.py` et nulle part ailleurs.
    origin: str = "http://localhost"
    hotes_copropriete: str = ""

    # Le REGISTRE DES COPROPRIÉTÉS d'une installation COMMUNE (#1894, spec §4.1 bis
    # et §4.2) : le chemin d'un fichier JSON qui les déclare — alias, hôtes, état,
    # base, fichiers, et le NOM des variables qui portent leurs secrets. L'`ORIGIN`
    # nomme alors l'hôte COMMUN, qui ne désigne aucune copropriété et ne fait que
    # rediriger ; `HOTES_COPROPRIETE` ne sert plus. Vide → installation propre à
    # une copropriété, comme avant. Lu par `installation_commune/declaration.py`.
    coproprietes_fichier: str = ""

    # Sécurité
    secret_key: str = "dev-secret-key-change-in-production"

    @field_validator("secret_key")
    @classmethod
    def secret_key_must_be_secure(cls, v: str) -> str:
        defaut = defaut_du_secret(v, "SECRET_KEY")
        if defaut:
            raise ValueError(defaut)
        return v

    cookie_secure: bool = True  # False uniquement pour dev HTTP local
    access_token_expire_minutes: int = 120
    refresh_token_expire_days: int = 7
    algorithm: str = "HS256"

    # Base de données — un serveur PostgreSQL, et rien d'autre
    database_url: str

    @field_validator("database_url")
    @classmethod
    def database_url_postgresql(cls, v: str) -> str:
        if not v.startswith("postgresql"):
            raise ValueError(
                "DATABASE_URL doit désigner un serveur PostgreSQL "
                "(postgresql+psycopg://utilisateur:mot-de-passe@hôte:5432/base)."
            )
        return v

    # Email
    mail_enabled: bool = False
    mail_from: str = "noreply@localhost"
    mail_from_name: str = "Ma Résidence"
    mail_username: str = ""
    mail_password: str = ""
    mail_server: str = "localhost"
    mail_port: int = 587
    mail_starttls: bool = True
    mail_ssl_tls: bool = False

    # Sauvegardes
    backup_dir: str = "/backups"

    #: Racine du volume des fichiers téléversés.
    #:
    #: 🔴 Elle était lue à SIX endroits avant le 19/09/2026 (#1026) : trois
    #: `os.getenv("UPLOADS_DIR")` et trois chemins écrits en dur
    #: (`RACINE_UPLOADS`, `UPLOADS_ROOT`, `PDF_DIR`). Six écritures d'un même
    #: chemin, c'est cinq occasions d'en oublier une le jour où le volume bouge
    #: — et un fichier écrit hors du volume n'est ni répliqué vers le standby
    #: par `bascule.sh`, ni sauvegardé par `backup.py`. Il est perdu à la
    #: première bascule, sans aucun signal. Elle ne se lit plus que par le
    #: contexte de copropriété (#1744), et un fichier ne se situe que par
    #: `utils/stockage` (#1748).
    uploads_dir: str = "/app/uploads"
    #  `backup_hour` (BACKUP_HOUR) n'existe plus (#2058) : l'heure d'une copropriété
    #  vit en base (`config_sauvegarde`, Admin › Maintenance). Une variable
    #  d'environnement inconnue est ignorée — un `.env` qui la porte encore démarre.
    #  La base `plateforme` du registre seule (`registre/sauvegarde`) : celle d'une
    #  copropriété se règle en base (#2058).
    backup_keep_versions: int = 7

    # Maintenance cron — clé partagée pour l'endpoint /admin/maintenance/rapport
    # Laisser vide pour désactiver l'enregistrement depuis le script cron
    maintenance_key: str = ""

    #  Les LEURRES (#2365) : une adresse de compte et une clé de maintenance que
    #  personne de légitime n'emploie jamais. Elles ne vivent que dans le `.env`
    #  du nœud — le dépôt est public, une valeur écrite ici se reconnaîtrait —, et
    #  le faux `.env.bak` ou les routes leurres de Caddy les montrent à qui fouille.
    #  Les EMPLOYER se journalise (`connexion_leurre`, `cle_maintenance_leurre`) et
    #  S6 de l'audit nocturne en fait un FAIL. Vides : aucun leurre, rien ne change.
    #  Lues par `utils/leurres` et nulle part ailleurs.
    leurre_adresse: str = ""
    leurre_cle_maintenance: str = ""

    #  Clé du bridge WhatsApp — la MÊME variable que lit le bridge : compose la
    #  lui donne sous le nom `WA_API_KEY`, l'API la reçoit par `env_file: .env`.
    #
    #  🔴 Elle était écrite DEUX fois avant le 02/10/2026 (#1596) : dans `.env`
    #  pour le bridge, et dans `ConfigSite.whatsapp_api_key`, saisie à l'écran
    #  d'administration pour l'API. Rien ne les confrontait, et un écart ne se
    #  voyait qu'au 401 de l'envoi. Elle ne se lit que par
    #  `utils/whatsapp.entetes_bridge`.
    #
    #  Pas de refus au démarrage ICI, contrairement à `secret_key` : c'est le
    #  bridge qui refuse une clé vide, d'exemple ou trop courte. Arrêter le site
    #  entier pour la clé d'un canal de diffusion serait disproportionné.
    whatsapp_api_key: str = ""

    #  Budget d'une photo jointe à un message WhatsApp, en kio.
    #
    #  🔴 Déclaré dans `docker-compose.yml` (`WA_PHOTO_BUDGET_KO`) et lu des DEUX
    #  côtés : ici, et par le bridge qui en dérive la borne de son corps JSON.
    #  Ce défaut-ci n'est qu'un repli hors conteneur — la valeur qui fait foi est
    #  celle de compose. Deux nombres écrits séparément divergeraient, et c'est
    #  ce qui a coûté un message le 19/09/2026 (#1057).
    wa_photo_budget_ko: int = 400

    class Config:
        #  `FICHIER_ENV` ne sert qu'à la suite de tests (#2539) : son conftest
        #  le pointe vers un fichier vide, pour qu'un `.env` de développement du
        #  poste (COOKIE_SECURE=false…) ne change pas ce que les tests jugent. En
        #  production il est absent : `.env` reste lu.
        env_file = os.environ.get("FICHIER_ENV", ".env")
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

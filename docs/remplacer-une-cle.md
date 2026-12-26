# Remplacer une clé qui a fuité

Une clé vue par quelqu'un d'autre (dépôt public, capture d'écran, courriel, poste perdu) se
**remplace**. L'effacer de l'endroit où elle a été vue ne suffit pas : l'historique de git, les
caches et les copies la gardent.

🔒 Chaque secret du projet a sa ligne ici : `api/tests/test_secrets_versionnes.py` échoue si un
réglage secret neuf n'y est pas. Aucune valeur ne s'écrit dans cette page.

## L'ordre des gestes

1. **Chez le fournisseur d'abord**, s'il y en a un (Google, Apple, Cloudflare, messagerie,
   Anthropic) : créer la nouvelle clé, puis révoquer l'ancienne une fois la nouvelle en service.
2. **Dans le `.env` des DEUX nœuds**, à la même valeur : le rôle alterne chaque nuit, et un nœud
   oublié rétablirait l'ancienne clé à la bascule suivante. Une valeur au hasard :
   `openssl rand -hex 32`.
3. **Recréer le service** sur l'**actif** seulement (`cat /opt/5hostachy/.active`) — un
   redémarrage ne relit pas le `.env` :
   `cd /opt/5hostachy && docker compose up -d api`.
4. **Vérifier l'usage**, pas la valeur : la colonne « Vérifier » ci-dessous.
5. **Chercher ce que l'ancienne a permis** : Admin › Exploitation › Maintenance, l’audit de sécurité de la nuit,
   et le journal de sécurité de l'API (`docker logs hostachy_api 2>&1 | grep securite`).

Un secret se colle dans un éditeur (`nano .env`) ou à une invite masquée, jamais en argument d'une
commande : il resterait dans l'historique du terminal et dans `ps`.

## Les clés du `.env`

« Script » : le geste est outillé, son mode d'emploi est dans son en-tête.
« **Non éprouvée** » : la procédure est écrite d'après le code, personne ne l'a encore jouée — la
jouer au calme, hors de 01:30–04:30, avant d'en avoir besoin.

| Clé | Ce que son remplacement fait tomber | Le geste | Vérifier |
|---|---|---|---|
| `SECRET_KEY` | **Tout le monde est déconnecté**, téléviseurs et montres compris ; les liens déjà envoyés (mot de passe oublié, adresse à confirmer, validation d'un point du conseil) ne marchent plus. C'est le but. Les mots de passe, les passkeys et les adresses de réponse par courriel restent valables. | Les cinq gestes ci-dessus. Au moins 32 caractères, sinon l'API refuse de démarrer. **Non éprouvée.** | Une session ouverte redemande le mot de passe |
| `POSTGRES_PASSWORD` | L'API perd la base entre les deux moitiés du geste : une minute au plus. | [Le mot de passe de la base](#le-mot-de-passe-de-la-base). **Non éprouvée.** | `/api/health` répond 200 |
| `DATABASE_URL` | — | Porte le mot de passe ci-dessus : les deux lignes changent ensemble. | idem |
| `PG_REPLICATION_PASSWORD` | La réplique du secours, qu'il faut refaire. | [Le mot de passe de la réplication](#le-mot-de-passe-de-la-réplication). **Non éprouvée.** | Le contrôle C37 est vert |
| `PLATEFORME_DATABASE_URL` | Le registre des installations. | Comme la base, avec le rôle `plateforme`. **Non éprouvée.** | Admin › Installations s'affiche |
| `MAINTENANCE_KEY` | Rien : les tâches de nuit la relisent à chaque passage. | Les cinq gestes. **Non éprouvée.** | Le lendemain, Admin › Exploitation › Maintenance montre les tâches de la nuit |
| `WHATSAPP_API_KEY` | L'envoi vers le groupe, le temps du redémarrage. L'appairage du téléphone reste. | Les cinq gestes, mais les **deux** services ensemble : `docker compose up -d api whatsapp-bridge`. **Non éprouvée.** | Admin › Services : WhatsApp « connecté » |
| `MAIL_PASSWORD` | Les alertes de l'installation. ⚠️ Les courriels de la copropriété suivent un autre réglage, en base (tableau suivant). | Changer chez la messagerie, puis les cinq gestes. **Non éprouvée.** | Un courriel d'essai arrive |
| `LEURRE_CLE_MAINTENANCE` | Rien : c'est un **faux**, montré exprès. Qu'il soit connu est normal ; qu'il **serve** est une alerte. | N'est jamais égal à `MAINTENANCE_KEY`. À changer seulement pour redevenir discret : `docker compose up -d api caddy`. | L'audit de la nuit |
| `CLE_SIGNATURE_BAUX` | **Les baux de toutes les installations.** | 🔴 Ne pas la remplacer à la main : `scripts/exploitation/creer-cle-baux.sh` le refuse exprès. C'est un transfert, qui demande une nouvelle époque dans `api/app/inscription/cles.py` et une version publiée. | — |
| `FCM_COMPTE_SERVICE` | Les notifications Android, le temps du geste. | Script `scripts/exploitation/poser-secret-push.sh`, puis révoquer l'ancienne clé dans la console Firebase. | Une notification arrive |
| `APNS_CLE` | Les notifications iPhone, le temps du geste. | Même script, puis révoquer sur le compte développeur Apple. | Une notification arrive |
| `GOOGLE_CLIENT_SECRET` | La connexion par Google. | Même script, puis supprimer l'ancien secret chez Google. | Une connexion par Google aboutit |
| `APPLE_CLE` | La connexion par Apple. | Même script, avec `--connexion` — sans lui, c'est la clé des notifications qui serait remplacée. | Une connexion par Apple aboutit |
| `REMONTEE_GITHUB_CLE` | L'envoi des signalements vers GitHub. | Nouvelle clé privée dans les réglages de l'App GitHub, en base64 sur une ligne, puis les cinq gestes ; supprimer l'ancienne. **Non éprouvée.** | Un signalement d'essai part |
| `DEMO_ADMIN_MOT_DE_PASSE` | Rien ailleurs que sur la démo. | Le `.env` de la **démo** ([`deploiement/demo`](../deploiement/demo/LISEZMOI.md)) ; pris en compte à la remise à zéro de la nuit. | Connexion à la démo |
| `DEMO_OPERATEUR_MOT_DE_PASSE` | idem | idem | idem |

## Les clés gardées en base

Elles se changent à l'écran, prennent effet aussitôt et suivent la réplique : rien à faire sur les
nœuds.

| Clé | Où | D'abord, chez le fournisseur |
|---|---|---|
| `smtp_password` | Admin › Services › Courriel | La messagerie qui envoie |
| `imap_password` | Admin › Services, réponses par courriel | La boîte qui reçoit |
| `llm_api_key` | Admin › Services, assistant IA | La console d'Anthropic : révoquer aussi l'ancienne, elle **se facture** |

## Les clés hors du `.env`

| Clé | Le geste |
|---|---|
| Jeton du tunnel Cloudflare | Script `scripts/exploitation/changer-jeton-tunnel.sh`, l'**actif d'abord** |
| Clé SSH entre les nœuds | [`restauration-complete.md`](restauration-complete.md), étape 7 |
| Secrets des Actions GitHub | Réglages du dépôt › *Secrets and variables* |

## Le mot de passe de la base

⚠️ Non éprouvée. Sur l'**actif**, les deux `.env` ouverts et prêts à être enregistrés :

1. `docker exec -it hostachy_postgres psql -U coprofirst -d coprofirst`, puis `\password` à
   l'invite : la saisie est masquée, et le serveur ne reçoit qu'une empreinte. La réplique du
   secours suit seule.
2. Enregistrer les deux `.env` : `POSTGRES_PASSWORD` **et** le mot de passe dans `DATABASE_URL`.
3. `cd /opt/5hostachy && docker compose up -d api`.

Pour le registre : `\password plateforme` à la même invite, puis `PLATEFORME_DATABASE_URL`.

Retour arrière : la connexion du point 1 ne demande pas de mot de passe, elle marche donc toujours ;
y reposer l'ancien, et remettre les deux `.env`.

## Le mot de passe de la réplication

⚠️ Non éprouvée. Il est écrit dans les deux `.env` **et** dans la réplique elle-même, d'où sa
reconstruction :

1. Sur l'**actif**, même invite que ci-dessus : `\password replication`.
2. `PG_REPLICATION_PASSWORD` dans les deux `.env`.
3. Sur le **secours** :
   `sudo bash /opt/5hostachy/scripts/exploitation/reconstruire-replique.sh --forcer` (dit ce qu'il
   ferait), puis `--forcer --oui`.

Pendant la reconstruction, l'actif n'a pas de secours : ne pas l'enchaîner avec un autre geste.

---
name: api-scaffold
description: "Code de l'API de 5Hostachy (FastAPI + SQLModel + Alembic) : modèle, schéma, routeur, migration, utilitaire, client API du front, et les tests pytest — un point d'entrée complet, ou toute écriture sous api/app ou api/tests. §0 porte la liste courte des portes uniques (backend, dépendances d'auth, sécurité du code) et §3 les règles des migrations, chargés d'office avant d'écrire sous api/app ou api/alembic ; §8 porte les conventions du backend (le détail des portes uniques), §9 ce que la suite pytest impose. À charger : avant de créer une entité, une ressource ou une route, d'écrire une migration ou un utilitaire, ou un test pytest."
argument-hint: "Describe the entity to create (e.g. 'Fournisseur with nom, siret, email')"
---

# API Scaffold — 5Hostachy

Génère un endpoint complet (backend + frontend client) en respectant toutes les conventions du projet.

## 0. Les portes uniques — avant toute écriture sous `api/`

Venues de `CLAUDE.md` le 02/12/2026 (#3191) : le hook `.claude/hooks/skill-avant-ecriture.py`
charge cette skill avant toute écriture sous `api/app/` ou `api/alembic*/`, et ce § est la
liste courte de chaque porte ; le détail, les pièges et les exceptions sont aux §8–9
(annexes), et pour la sécurité à `security-audit` §11. Un test refuse la copie.

### 0.1 Backend

- **Modèle** dans le module de son domaine (`app/models/<domaine>.py`), importé par
  `models/__init__.py` — jamais dans `core.py` (🔒 `test_core_sans_modele_neuf.py`,
  `test_modeles_enregistres.py`). Champs et tables en français ; noms anglais existants
  figés (`test_nommage_francais.py`).
- **Horloge** : `horloge.maintenant()` (UTC naïf, champ `NaiveDatetime`), le jour du résident
  `horloge.aujourd_hui()` — jamais `datetime.utcnow()`, `date.today()` ni `datetime.now()`
  sans fuseau (🔒 `test_horloge.py`).
- **Une copropriété** : `app/contexte.py` (`nouvelle_session`, `moteur`, `courante`,
  `etat`) — jamais `engine`, `SessionLocal` ni `settings.database_url|secret_key|…`
  (🔒 `test_contexte_source_unique.py`, `test_etancheite_coproprietes.py`).
- **Le fil de la boucle ne lit pas la base** (#3897, `app/boucle`) : une valeur gardée en
  mémoire et relue en base passe par `utils/cache_relu.valeur` — jamais un `contexte.etat`
  et une session à soi (🔒 `test_cache_relu_source_unique.py`) ; un libellé de lieu servi se
  déclare dans `LIEUX` (`perimetres/servi.LieuxServis`), qui le calcule à la lecture. Détail §4.
- **Lire ou 404** : `utils/recuperer.ou_404` ; **lire puis 403** :
  `auth/appartenance.exiger_objet_autorise` ; **rendre** : `Schema.model_validate` ou
  `utils/lecture.lire_objet`.
- **Énumération** : `utils/valeurs.valeur(x)` ; écrite pour une personne, son `libelle_*`.
- **Un libellé servi se dit dans la langue de la requête** (#3389) : une fonction « à langue »
  (`langue: str = LANGUE_PAR_DEFAUT`) reçoit toujours `langue` — `langue_de_la_requete`, ou
  `LANGUE_PAR_DEFAUT` écrit à l'appel pour un texte qui reste français (🔒
  `test_langue_explicite.py`, plafond vide depuis #3392) ; un champ CALCULÉ d'un schéma de
  lecture la lit par `schemas_libelles_langue` (`dans_la_langue`, posé par la lecture). Une
  table de libellés française (`STATUT_LABELS`, `COLONNES_KANBAN`, `LIBELLES_*`) ne se lit
  pas en direct dans un routeur : la fonction de son module la sert dans la langue
  (`libelle_etat`, `colonnes_kanban`, `libelle_nature`…) — 🔒 `TABLES_LUES_TOLEREES`, même
  test, plafond décroissant.
- **Langue d'une personne** (FR, ou EN seconde langue d'interface, #3291) : `utils/langue` ;
  **terme de copropriété traduit** : `utils/glossaire` ; **un refus** se lève en français et
  sa phrase va au catalogue `utils/messages_api.json` (🔒 `test_messages_api.py`) — détail §8
  (`CONVENTIONS.md`) ; **texte juridique traduit** : servi seulement relu par un juriste, le
  français faisant foi — `utils/textes_legaux/traductions` (#3303) ; **la langue d'un
  envoi** (cloche, courriel, PDF personnel) : `langue.langue_des_envois` — un courriel par
  `utils/email/langue_envoi` (sa version anglaise dans `seed/emails/en`, une valeur du
  contexte qui se dit selon la langue par `selon_langue`), une cloche par `cloche.rediger`
  et la section `notifications` du catalogue, une phrase composée sur le patrimoine (constats,
  explication d'un lot) par la section `patrimoine`, un document par la section `documents` — le
  suivi des affaires dans la langue du demandeur, la fiche arrivant dans celle choisie à
  l'impression (`?langue=`, sinon celle du lecteur), le compte rendu CS reste en français
  (🔒 `test_courriels_anglais.py`, `test_cloche_langue.py`,
  `test_suivi_affaires_pdf_langue.py`, `test_consignes_anglais.py`, #3298, #3338).
  **Exception au « contenu saisi reste dans sa langue »** : les consignes de l'arrivant, que
  le conseil valide en anglais — la seule porte est `utils/consignes_anglais` (une version
  proposée n'est jamais servie).
- **Archiver**, pas de colonne `actif` par réflexe : `utils/archivage.REGLES`.
- **Lot** : `utils/designation_lot` (nature), `utils/perimetres/lots` (périmètres).
- **Destinataires** : `app/utils/destinataires.py` ; **diffusion** vers le groupe :
  `utils/diffusion` ; **service activé ?** : `utils/services.service_actif`.
- **PDF** : `app/utils/pdf_theme.py`, rendu hors du process par `app/utils/pdf_rendu.py`
  (enfant `spawn`, jamais `fork`).
- **Tâches planifiées** : `app/utils/taches.TACHES_PERMANENTES`, enregistrées par copropriété.
- **Contrat de l'API** (`api/app/contrat/reference.json`), tables publiées pour les apps
  (`front/tables-clients.json`) et constantes de l'API publiées pour elles
  (`api/app/contrat/constantes-clients.json`), et le glossaire (`api/app/contrat/glossaire.json`) :
  générés, jamais édités ; un retrait s'annonce dans
  `RETRAITS` — et jamais tant qu'une version publiée d'une app s'en sert : son contrat est
  figé dans `app/contrat/circulation/` ; une version publiée — piste de test comprise — porte
  une étiquette `vX.Y.Z` dans son dépôt, et la CI refuse celle qui n'est pas déclarée
  (🔒 `test_contrat_versions_en_circulation.py`, `check_versions_en_circulation.py`, #2744, #2919).
- **Périmètre par défaut** : `app/utils/perimetres/arbre.py` —
  `est_perimetre_par_defaut(codes)`, `perimetre_cible_json(codes)`,
  `perimetre_defaut_liste()`, qui lisent la racine dans l'arbre (`code_par_defaut`) ; le code
  « résidence » n'est écrit que par le seed (🔒 `test_perimetre_racine_source_unique.py`,
  exception déclarée : `Document.perimetre`, autre axe — *qui lit* un fichier).

### 0.2 Dépendances d'auth, prédicats, appartenance

| Dependency | Usage |
|-----------|-------|
| `get_current_user` | Tout utilisateur connecté |
| `require_cs_or_admin` | Création/modification de contenu |
| `require_admin` | Suppression de ce que la copropriété partage (catégorie `administration` de `SUPPRESSIONS`), config système |
| `require_operateur` | Supervision technique et base (`/admin/maintenance/sante`, `/admin/db/*`…) — l'opérateur de la plateforme, pas l'administrateur de la copropriété (#1750). Sur une instance commune, désigné par l'exploitant (`operateurs` de la déclaration) : `auth/operateur.roles_effectifs` |
| `require_proprietaire` | Fonctions propriétaires |
| `require_questions_reglement` | Questions au règlement : `require_proprietaire`, puis la case de l'admin qui ouvre l'usage aux copropriétaires (le CS passe toujours) |
| `lecteur_du_compte` | Une route de LECTURE du compte qu'une portée ouvre : la session, ou le jeton d'un appareil dont le sujet est un compte — la montre (`GET /notifications`, #2771), la TV (cloche, Fil, Communauté et leurs fichiers, #3182), la bannière d'un téléphone (`GET /appareils/avertissement`, #4053). Ce qu'une portée ne reçoit pas d'une route se déclare dans `Portee.retenues`, et la route passe sa réponse à `deps.projeter_pour_l_appareil` (#3390, #3417) |
| `ecran_de_hall_coupe` | L'écran de hall, coupé (#3183) : 401 à tout appelant, sur les lectures que le contrat garde tant que la 1.2 de l'app iOS circule |

Ces huit-là refusent (401 ou 403). `lecteur_du_compte` lit un **jeton d'appareil** par UNE
porte, `deps._appareil_autorise` — comme `utilisateur_ou_anonyme`, qui rattache la mesure
d'audience de la TV et de la montre à leur compte (#3195) —, qui relit à chaque requête la table des routes ouvertes par
portée, `auth/jetons_appareil.PORTEES` — défaut fermé ; ouvrir une route à un appareil est une
ligne de cette table (🔒 `test_jetons_appareil.py` balaie toutes les routes, chaque portée). La délégation n'en a pas : elle est en **lecture seule**
(#1534) — l'aidant lit ce que lit la personne aidée, par `utils/delegations_actives`.
🔒 `test_autorisation.py` refuse une dépendance qu'aucune route ne prend.

Deux portes authentifient sans session : la **clé partagée** des tâches planifiées
(`auth/cle_maintenance.exiger_cle_maintenance`) et la **signature d'une installation**
(`registre/gardes.exiger_signature`). Une route montée sans dépendance est publique, à clé ou
signée — chaque dispense est déclarée dans `test_autorisation.py`. Le refus « réservé au
conseil » s'écrit `deps.exiger_moderateur(user, motif)` ; tout autre refus hors d'`auth/` se
déclare (🔒 `test_autorisation_regles_locales.py`, #2911 #2942). Les
**prédicats** disent sans refuser ; ils s'appellent, jamais ne se redérivent :

| Prédicat | La question |
|---|---|
| `est_moderateur(user)` | conseil syndical **ou** admin — « qui modère » (🔒 `test_moderateur_source_unique.py` refuse `has_role(conseil_syndical, admin)` en ligne) |
| `est_rattache_au_lot(user, lot_id, comme=…)` | « ce lot est le mien » (lien actif exigé) ; `comme` en restreint la nature — donner à bail exige un lien copropriétaire (#1535) |
| `peut_commenter` / `peut_editer` | l'auteur, le « saisi pour », l'admin (+ le CS pour commenter) ; une actualité : le CS et son auteur (#1091) |

Les règles d'**appartenance** — « cet objet est-il le mien ? » — vivent dans
`auth/appartenance.py`, jamais chez un routeur ; elles ne sont pas fondues en une
fonction, et c'est voulu (`security-audit` §11). 🔒 `test_appartenance_source_unique.py`.

- **Une route qui reçoit un `lot_id`** (chemin, requête, formulaire ou corps) pose la
  question — `est_rattache_au_lot` ou `exiger_lot_du_bailleur` —, ou se réserve au
  CS/admin, ou se déclare dans `ROUTES_SANS_QUESTION` avec sa raison (#1535).
  🔒 `test_appartenance_lot_source_unique.py`.
- **Une liste qui FILTRE appelle le prédicat du geste qui REFUSE**, jamais sa copie : une
  règle qui rend `False` ou fait `continue` ne lève rien (#1551). Les trois contrôles
  ci-dessus lisent le contenu sur l'AST (`security-audit` §3 bis).

### 0.3 Sécurité — les portes du code

Pour chaque porte, le détail est à `security-audit` §11. Conteneurs durcis, dépôt public et
hôtes fictifs valent hors du code de l'API : ils restent dans `CLAUDE.md`.

- JWT HS256 en cookies `httponly=True`, `secure=settings.cookie_secure`,
  `samesite="strict"` ; CORS en liste explicite, jamais `["*"]` avec `credentials=True` ;
  limitation de débit (slowapi) sur `/auth/*` et sur toute route qui éprouve un secret — mot
  de passe ou clé partagée —, une constante par intention, comptée par visiteur et par route (`utils/limiter`) ; 🔒
  `test_limites_debit_auth.py` relève ces routes par ce qu'elles appellent.
- **Réglages** : `PUT /config` n'écrit qu'une clé déclarée dans `utils/reglages`, une clé
  n'appartient qu'à un onglet, un réglage écrivable est lu ; qui règle quoi :
  `docs/carte-reglages.md`, générée (🔒 `test_reglages_liste_blanche.py`,
  `test_carte_reglages.py`, `test_reglages_lus.py`).
- **Jetons** stockés par leur empreinte (`auth/empreinte_jeton.empreinte`), jamais en clair
  (🔒 `test_jetons_empreinte.py`).
- **Le compte d'une adresse** : `auth/adresse_compte` (🔒
  `test_adresse_compte_source_unique.py`, qui refuse une comparaison sur `Utilisateur.email`). **Changer d'adresse est une demande** :
  `utils/verification_adresse.demander_changement_adresse` (🔒 `test_changement_adresse.py`).
- **Journal de sécurité** : `utils/journal_securite.journaliser_securite`, jamais un `logger`
  local ; toute fonction qui y écrit est déclarée, avec sa raison, dans `GESTES_SENSIBLES`
  (`api/tests/aides_gestes_sensibles.py` : la table vit dans les tests), et toute entrée y
  écrit (#2941) ; **jamais de donnée personnelle dans une
  ligne de journal** (un identifiant, jamais une adresse, un mot de passe ou un jeton) ;
  niveau `WARNING`, jamais `ERROR` (🔒 `test_journal_securite.py`).
- **L'adresse d'une requête dans un journal** : son gabarit complet, `route_servie.gabarit(scope)`,
  jamais `request.url` (un chemin porte parfois un jeton) ni `scope["route"].path` (sans le
  préfixe du paquet) — 🔒 `test_journal_acces.py` (#3900). **Une erreur SQL** se tait sur ses valeurs
  à la source, `erreurs_sql`, que tout module qui crée un moteur importe — 🔒 `test_erreurs_sql.py`,
  et au journal du serveur, réglé sur nos seules connexions — 🔒 `test_journal_postgresql.py` ;
  un schéma, par `erreurs_validation` (`app/__init__`) — 🔒 `test_erreurs_validation.py`.
- **HTML d'un utilisateur côté serveur** : `utils/html_sur` (🔒 `test_html_sur.py`).
  **Qui a écrit un courriel reçu** : `Authenticite.expediteur` (🔒 `test_courriel_expediteur.py`).
  **Courriel reçu lu par le modèle** : `utils/ia_courriel.lire_un_courriel`, qui ne rend
  que du texte (🔒 `test_ia_courriel.py`, `test_canari_ia.py`).
- **Leurres** : registre `utils/leurres`, valeurs dans le `.env` du nœud seulement
  (🔒 `test_leurres.py`). **Clé du bridge** : vers `whatsapp.adresse_du_bridge` seulement
  (🔒 `test_adresse_bridge.py`).
- **Téléversement** : `utils/fichiers.enregistrer_fichier_recu` et nulle part ailleurs ; un
  routeur nomme une famille de `FAMILLES` (🔒 `test_televersement_source_unique.py`,
  `test_signature_fichiers.py`). **Aucune image décodée dans le process de l'API**
  (`utils/images`, 🔒 `test_images_hors_process.py`). **Un fichier servi se lit par son
  porteur** (`utils/visibility/fichiers.exiger_fichier_lisible`, 🔒
  `test_acces_fichiers_porteur.py`). **Un fichier se situe par `utils/stockage`**
  (🔒 `test_stockage_source_unique.py`).

## Procédure

> 🔴 **Réécrite le 23/09/2026 (#1046).** Cette skill enseignait un backend disparu :
> modèle dans `core.py`, trois schémas dans `schemas.py`, colonne `actif` sur toute
> table, `session.get` + 404, `body.dict()`, client ajouté à `api.ts`. La suivre
> violait la modularité (rang 1) — et une skill se relit exactement au moment où
> l'on crée quelque chose, c'est-à-dire là où elle fait le plus de dégâts.
>
> Règle d'écriture : elle dit **où la vérité se lit**, elle ne la recopie pas. Les
> chiffres (nombre de modules, dernier numéro de migration) se mesurent dans le
> dépôt au moment du geste.

### 1. Modèle SQLModel — `api/app/models/<domaine>.py`

Le modèle va dans le module de **son domaine** (`acces`, `communaute`,
`prestataires`, `gouvernance`, `tickets`…). Un domaine neuf reçoit son propre
module. **Jamais `core.py`** : `test_core_sans_modele_neuf.py` y refuse toute
classe de plus (#779 l'a ramené sous 500 lignes ; le contrôle de modularité ne
juge que sa longueur, pas ce qu'on y range).

Le code de départ : `GABARIT.md`, §1.

⚠️ **Une date de modèle s'annote `NaiveDatetime`** (`from pydantic import
NaiveDatetime`), jamais `datetime` : depuis sqlmodel 0.0.45, `datetime` donne
une colonne consciente du fuseau qui REFUSE à l'écriture la date naïve de
`horloge.maintenant()` (#1412). 🔒 `test_horloge.py` refuse une telle colonne.
Un schéma pydantic (`EntiteRead`) garde `datetime` : il n'écrit rien en base.

⚠️ **L'heure s'écrit `horloge.maintenant()`** (`from app.utils import horloge`),
jamais `datetime.utcnow()` : déprécié depuis Python 3.12, et refusé par Ruff
`DTZ003` sur `api/app/` (#1047). Elle rend de l'**UTC naïf**, la forme de
toutes les dates en base — `now(timezone.utc)` rendrait une date consciente,
qui lève à la première comparaison avec une date lue en base. Et **par son
module**, jamais importée seule : des variables locales s'appellent déjà `maintenant`.
Un champ `date` (jour civil) : `Field(default_factory=horloge.aujourd_hui)`,
le jour de Paris — jamais `date.today` (#1565, règle au §0.1).

Puis **l'enregistrer** dans `app/models/__init__.py` — c'est cet import qui
déclare la table à SQLModel. Oublié, elle manque à `create_all` sans un mot.

⚠️ `core.py` **ré-exporte** les modèles extraits — et ces imports enregistrent :
`alembic/env.py` n'importe que `core`. Pour un modèle NEUF, importer depuis son
module de domaine, et le déclarer dans `models/__init__.py` (#1157).
🔒 `test_modeles_enregistres.py` refuse un module que `import app.models.core`
ne charge pas.

**Règles modèle :**
- `__tablename__` = snake_case français ; champs en français snake_case
- Timestamps : suffixe `_le` → `cree_le`, `mis_a_jour_le`
- FK : `{modele}_id = Field(default=None, foreign_key="table.id")`
  — et `index=True` si la colonne se filtre : PostgreSQL n'indexe pas une clé étrangère seul
  (🔒 `test_index_cles_etrangeres.py`, `PLAFOND` décroissant, #3430)
- Enums : `class MonEnum(str, Enum)` → slugs français lowercase. Une colonne d'état
  (`statut`, `etat`, `statut_*`) en texte déclare ses valeurs, lues dans le code, dans
  `VALEURS_ADMISES` ; les états au vocabulaire en commentaire sont figés (`ETATS_LIBRES`,
  qui ne fait que baisser) — 🔒 `test_colonnes_etat_fermees.py` (#2954)
- JSON stocké en `str` → parsé par `@field_validator` dans le schéma Read
- 🔴 **Pas de colonne `actif` par réflexe.** Un objet qui doit quitter les listes
  se déclare dans `utils/archivage.REGLES` — la règle unique, testée contre les
  modèles réels. Un booléen de plus ferait une seconde façon de disparaître.
- Une relation (`Relationship`) empêche plus tard de DÉPLACER le modèle sans
  cycle d'import : `Publication` a été le dernier modèle retenu dans `core.py`
  pour cette raison, jusqu'à sa suppression (#1177, 30/09/2026). Ne l'ajouter
  que si un `select` explicite ne suffit pas.

### 2. Schémas Pydantic — là où ils servent

Trois formes par entité exposée ; **tout schéma REÇU hérite de `schemas_communs.CorpsRecu`**, qui borne ses
textes (`TexteCourt` : une ligne) — un schéma de LECTURE jamais (🔒 `test_textes_recus_bornes.py`) :

Le code de départ : `GABARIT.md`, §2. `model_config = ConfigDict(extra="forbid")` n'existe que là où un schéma d'entrée
doit **refuser** les champs inconnus (`routers/tickets/lot.py`) : c'est une autre
décision que `from_attributes`, pas une seconde manière de l'écrire.

**Où les mettre :**
- partagés par plusieurs routeurs → `app/schemas_<domaine>.py`, ré-exporté par
  `schemas.py` ;
- propres à UN routeur (le corps d'un geste, la réponse d'un écran) → à côté de
  lui, dans le routeur ou son `_schemas.py`.
- servis tels qu'un utilitaire les CALCULE (`app/utils/…`) → dans le module de cet
  utilitaire, que le routeur importe : `utils/tableau_charges` (`TableauCharges`,
  rendu par `tableau_des_charges`), `utils/constats` (`Constat`, servi par deux routeurs).
- ⚠️ `schemas_communs.py` n'importe RIEN du projet : c'est ce qui évite le cycle
  `schemas` ⇄ `schemas_tickets`. Ne pas lui en ajouter.

### 3. Migration Alembic — `api/alembic/versions/NNNN_slug.py`

Le numéro suit le plus élevé présent dans `alembic/versions/` (le lire, ne pas le
deviner) ; le fichier porte un **slug** qui dit ce qu'il fait.

Le code de départ : `GABARIT.md`, §3.

**Règles migration** (venues de `CLAUDE.md`, #3191 ; le générique :
`standards/06-donnees-et-integrite.md` §3) :

- **Deux chaînes, deux bases** : `alembic/` migre la base d'une copropriété ;
  `alembic_plateforme/` migre la base `plateforme` du registre des installations, par
  `python -m app.registre.migrer` — jamais `alembic upgrade head`. Ses tables ont leurs
  métadonnées (`registre/modeles.registre_plateforme`), jamais sous `app/models/`
  (🔒 `test_registre_inscription.py`).
- ID séquentiel à 4 chiffres (`0087`, `0088`…). **Jamais** modifier une migration
  existante : en créer une nouvelle.
- **Jamais de f-string dans `op.execute()` pour une valeur** → `text(...).bindparams(...)`.
  Un identifiant s'interpole depuis une constante du fichier, dit en commentaire.
  🔒 `test_migrations.py`, qui lit les deux chaînes (`aides_migrations.CHAINES`) ; Ruff `S608`
  sur `api/app/` et sur les deux chaînes de migrations (`api/ruff.toml`, #2948).
- `start.sh` a `set -e` : une migration qui plante bloque le conteneur.
- **Une migration reste compatible avec la version précédente du code** (#1757) : revenir en arrière n'est qu'un
  changement d'image, sans restaurer la base. **Ajouter, puis retirer — jamais dans la même version** : une
  colonne neuve est nullable ou porte un `server_default` ; retirer, renommer, passer à `nullable=False` est un
  second temps, annoncé dans `CONTRACTIONS` (`tests/aides_contractions.py`) par le lot où le code cesse d'en
  dépendre ; une TABLE retirée se déclare aussi dans `import_copropriete.TABLES_RETIREES`, sans quoi ses
  sauvegardes d'avant ne se restaurent plus (#3098) ; une colonne rendue FACULTATIVE, dans `RELACHEMENTS`, avec
  la version déjà servie qui tolère d'y lire un vide (#4370). Pas de SQL brut qui retire ou renomme. 🔒
  `test_migrations_compatibles.py`, sur les deux chaînes.

Et :
- tester l'existence d'une colonne avant `add_column` par
  `utils/colonnes_presentes.colonnes_presentes(op.get_bind(), TABLE)`, jamais par une requête
  en f-string ; lire un texte servi par `utils/textes_livres.lire_texte`. Seize migrations
  recopiaient la première, trois la seconde : `test_textes_livres.py` refuse, au-delà de
  `DERNIERE_FIGEE`, une migration qui lit `get_columns` elle-même ou recopie le corps d'une aide
  (empreinte d'AST, #2950).
- **Le second temps d'un retrait** (`drop_column`, `drop_table`) se prouve sans perte
  SUR LA PRODUCTION avant la fusion (`standards/06` §3, #2937) : jouer sur l'actif la
  requête qui montre que la colonne ne porte rien qui ne soit repris ailleurs —
  `docker exec hostachy_postgres psql -U coprofirst -d coprofirst -Atc "select
  count(*) from <table> where <colonne> is not null"`, ou la comparaison avec la
  colonne qui la reprend —, puis écrire date, requête et résultat dans
  `PREUVES_SANS_PERTE` (`tests/aides_contractions.py`) — `test_migrations_compatibles.py` refuse le retrait sans
  elle. Une session sans SSH (cloud) donne la requête dans sa PR et ne fusionne pas.
- Corriger un texte **livré** en base (FAQ, modèle d'e-mail) : `utils/textes_livres.remplacer_si_intact` — il ne touche que les lignes intactes. Recopié quinze fois avant le 24/09/2026 ; `test_textes_livres.py` refuse la seizième copie.

### 4. Routeur FastAPI — `api/app/routers/`

Le code de départ : `GABARIT.md`, §4.

- **`ou_404(session, Modele, id, "libellé")`**, jamais `session.get` + `raise
  HTTPException(404)` : le 404 nomme ce qui manque, et c'est écrit une fois.
- **`model_dump()`**, pas `.dict()` (déprécié). 🔒 `test_model_dump_pas_dict.py` (#2956).
- **Rendre un objet** : `return obj` ou `EntiteRead.model_validate(obj)` ; s'il
  y a des champs CALCULÉS, `lire_objet(EntiteRead, obj, champ_calcule=…)`
  (`app/utils/lecture.py`) — jamais `EntiteRead(id=obj.id, nom=obj.nom, …)`,
  où un champ oublié part à son défaut sans un mot.
  🔒 `test_lecture_colonne_par_colonne.py` (#1563).
- **Une LISTE ne lit pas une table par élément** (#1838) : ce que chaque ligne
  lit autour d'elle (auteur, bâtiment, compte, repli) se lit UNE fois pour la
  liste — `recuperer.precharger(session, Modele, ids)` pour les `session.get` /
  `ou_rien` (garder la liste rendue : la session ne retient ses lignes que
  faiblement), une requête groupée (`group_by`, `in_`) pour le reste. Modèle :
  `routers/tickets/lecture_groupee.py`, où l'objet seul passe par le même
  chemin avec une liste d'un élément. 🔒 `test_requetes_listes_affaires.py` : le
  compte de requêtes de `/tickets` et `/flux` est le même pour 5 et 40 affaires ;
  `test_requetes_listes_communaute.py` tient de même les idées, les annonces, le fil
  (sondages, idées, annonces) et les commandes de badges (`LISTES`, #3431). Les comptes
  de votes d'une liste : `utils/votes_communaute` ; ses réponses :
  `reponses_communaute.reponses_des_cibles`.
- **Suppression** : chaque route `DELETE` se range dans une catégorie de `SUPPRESSIONS`
  (🔒 `test_suppressions.py`, #3433), tenue par ce que la route prend — `administration`
  (`require_admin`, `require_operateur`), `gestion_du_conseil` (objets de gestion nommés,
  `require_cs_or_admin` ou `exiger_moderateur`), `titulaire` (ce qui n'appartient qu'à lui :
  appareil, notification, masquage — un droit de la personne, jamais passé sous
  `require_admin`), `auteur` (ce qu'il a publié). Supprimer une annonce, un sondage ou une
  idée emporte les réponses et les votes des autres : décidé le 13/12/2026 (#3487).
- **Une coroutine ne touche pas la base** (#3481) : l'API sert d'un seul processus, et une
  `async def` tourne SUR la boucle. Une route qui n'attend rien s'écrit `def` ; une qui
  attend (l'IA, un courriel, le corps reçu) confie la lecture, la règle et le commit à une
  fonction `def` passée à `run_in_threadpool(f, …)`, et ne relit sur la boucle aucun
  attribut d'un objet commité (il se relirait en silence) : modèles
  `utils/points_conseil_expedition.expedier`, `utils/llm.demander`. Elle ne passe pas
  non plus `session` à une fonction synchrone (`config_llm(session, …)`, `ou_404`, une
  lecture de domaine) : cette fonction lirait la base sur la boucle (#3500). 🔒
  `test_coroutines_attendent.py` (aucun `session.…` dans une coroutine, aucune session
  passée hors de `run_in_threadpool`, exceptions dans `SESSION_PASSEE_SANS_REQUETE`) et
  `test_base_hors_boucle.py`, `test_base_hors_boucle_ia.py` (le fait : aucune instruction
  SQL émise dans le fil de la boucle, `aides_boucle`).
- **Un champ calculé ne lit rien** (#3897) : FastAPI joue une route `def` et la
  validation de sa réponse dans un fil, puis la SÉRIALISE sur la boucle — un
  `@computed_field` s'y évalue. Ce qu'il sert se calcule donc à la lecture, dans le fil de
  la route : un libellé de lieu par `LieuxServis` (`LIEUX`, puis `self._lieu(…)`), tout
  autre dérivé par `lire_objet(Schema, obj, champ=…)`. Le 22/12/2026, un champ calculé
  lisait l'arbre des périmètres, cache expiré et les quinze connexions prises : la boucle
  a attendu trente secondes ce qu'elle seule pouvait faire rendre, et le site a basculé.
  Trois filets : `cache_relu` ne relit jamais dans ce fil (la dernière valeur, sinon le
  repli) ; le pool y refuse une connexion plutôt que de l'attendre
  (`database.ReserveBornee`, `ConnexionRefusee`) ; 🔒 `aides_boucle.rien_sur_la_boucle`
  fait échouer tout test dont une requête y touche la base (`TESTS.md`).
- **Une requête ne prend pas une seconde connexion** (#3899) : une lecture appelée par
  une route reçoit la session de la route, jamais `contexte.nouvelle_session()` pendant
  que celle-ci tient la sienne. Quinze requêtes qui attendent chacune leur seconde ne
  rendent jamais la première : le pool (`database.ReserveBornee`) ne l'attend donc
  qu'`ATTENTE_SECONDE` (`app/connexions_tenues`), puis la refuse. 🔒
  `tests/aides_connexions.py`, sur toute la suite : une nouvelle se refuse, les
  connues se déclarent dans `SECONDES_CONNEXIONS`, avec leur raison.
- Une règle d'appartenance (« cet objet est-il le mien ? ») va dans
  `auth/appartenance.py`, jamais dans le routeur (#1028).

**Monter le routeur** : `app.include_router(<module>.router)` dans `main.py`, ou
dans le `__init__.py` de son paquet s'il en a un.
🔒 `api/tests/test_routeurs_montes.py` refuse un routeur que personne ne monte —
ses URL rendraient 404, et rien d'autre ne le dirait.

⚠️ **Dans un paquet, l'ORDRE d'inclusion décide.** FastAPI retient la première
route qui correspond : un `/admin/{type}/{id}` inclus avant `/admin/imports/{id}`
l'avale. C'est ce qui a tué les deux écrans d'import le 22/09/2026 (#1151).
Inclure le plus spécifique d'abord ; `test_routes_masquees.py` le tient pour
`acces`.

⚠️ Un fichier de routeur qui dépasse 500 lignes se découpe par NOTION, pas par
intervalle de lignes, avec le même préfixe : les URL publiques ne bougent pas
(`copropriete_patrimoine`, `prestataires_archivage`, `auth_profil`).

**Dépendances d'auth :** le tableau fait foi au §0.2 — avec les **prédicats**
(`est_moderateur`, `peut_editer`…), qui s'appellent et ne se redérivent jamais.

### 5. Client API frontend — `front/src/lib/api/<domaine>.ts`

Le client s'ajoute dans le **module de son domaine** du paquet
`front/src/lib/api/` (`acces`, `patrimoine`, `communaute`…) — **jamais** dans un
`api.ts` ressuscité à la racine, et jamais recopié dans un écran (38 routes
l'étaient avant le 06/09).

Le code de départ : `GABARIT.md`, §5.

Le type va dans `front/src/lib/api/types.ts`.

### 6. Dates affichées — `app/utils/dates_fr.py`, jamais un `strftime` local

Toute date **destinée à être lue** (email, PDF, réponse affichée telle quelle) passe
par les helpers partagés :

```python
date_longue(d)            # 25 juillet 2026
date_courte(d)            # 25/07/2026
datetime_longue(dt)       # 25 juillet 2026 à 09:05
datetime_longue_paris(dt) # horodatage naïf UTC de la base → heure de Paris
jour_mois(d, langue)      # 15/12 · 15 December — un instant UTC passe d'abord par horloge.a_paris
```

`api/tests/test_dates_fr.py` **échoue en CI** si `%B` `%b` `%A` `%a` apparaissent
dans `api/app/` : ces motifs traduisent le mois ou le jour selon `LC_TIME`, ce qui a
produit des mois en anglais sur la fiche arrivant (26/07/2026).

⚠️ Les `strftime("%Y-%m-%d")` / `("%Y-%m")` restants sont des **clés machine**
(requêtes SQL, agrégats de télémétrie, noms de sauvegarde) : **ne pas les
« factoriser »**, ce ne sont pas des formats d'affichage.

### 6 bis. Avant d'écrire un utilitaire : celui-là existe peut-être (#1561)

Les modules de `api/app/utils/` les plus importés n'étaient enseignés par aucune
consigne — « grep le pattern existant » était la seule. **Une ligne de routage
par notion** ; le nombre d'importeurs se compte par `grep`, il ne s'écrit pas ici.
Chacun porte, en tête de fichier, le pourquoi et la règle arbitrée :

| Ce qu'on veut faire | Le module |
|---|---|
| dire si une affaire est close (`close`, servie aux deux clients) | `utils/etat_affaire` |
| lire ou refuser un équipement (la liste vit en base) | `utils/equipements` |
| fermer un geste en mode démo (`MODE_DEMO`) | `utils/demo` |
| dire **qui une réponse dans la discussion d'une affaire prévient** (l'auteur, ceux qui y ont écrit, le conseil si un résident écrit) | `utils/participants_affaire` — lu à l'envoi : qui ne lit plus l'affaire ou a masqué celui qui écrit n'en reçoit rien |
| un geste **hors de la base** (effacer un fichier, avertir un téléphone) qui ne doit partir **qu'après le `commit`** | `utils/apres_validation` (`retenir`) — un `rollback` l'oublie |
| supprimer un compte, et classer une colonne qui désigne un compte **sans clé étrangère** | `utils/suppression_compte` (`COMPTES_SANS_CLE`, 🔒 `test_suppression_compte_restes.py`) |
| un geste qui **lâche un fichier** (le remplacer, le retirer, supprimer l'objet qui le cite) | `utils/fichiers_sans_porteur.effacer_apres_validation` — parti après le `commit`, sauf s'il est encore cité (`photos.citations`) ; 🔒 `test_fichiers_laches.py` (#3832) |
| **effacer un fichier** du volume `uploads` | `stockage().supprimer`, la seule porte : elle note l'effacement en base (`utils/effacements`) et retire la ligne `fichier_recu` qui gardait la clé (#3888), et le pair le rejoue quand il prend la main — un `unlink` direct laisserait le fichier revenir avec lui ; 🔒 `test_effacements_par_le_stockage.py`, `test_effacements_rejoues.py` (#3878) |
| prévenir quelqu'un **dans l'application** (la cloche) | `utils/cloche` (`sonner`, `sonner_systeme`) — la porte unique, qui obéit au profil ; jamais une ligne écrite dans la table à la main |
| savoir **ce qu'est** une affaire (actualité, affaire suivie, catégorie réservée, statut de départ) | `utils/nature_affaire` — dérivé, jamais saisi ; `utils/categories_ticket.libelle_categorie` pour le libellé français d'une catégorie |
| marquer un texte « Rédigé avec l'assistant IA » | `utils/assiste_ia` (`marquer`) ; les usages de l'assistant (modèle, prompt, plafond) se déclarent dans `utils/llm_usages` |
| décrire un **badge d'accès** (Vigik, télécommande) | `utils/types_acces` ; ses porteurs se LISENT par `utils/porteurs_acces`, la ligne d'import se rattache par `utils/resolution_acces` — rien n'enregistre un porteur |
| savoir si un **service** est activé (IA, diffusion, réponses par courriel) | `utils/services` (`service_actif`, `cle_actif`) — jamais la clé lue à la main ; un service neuf s'y déclare, et l'écran Admin › Services le montre seul |
| lire la **configuration du site** | `utils/config_site` (`config_site`, `contexte_site` ; des clés ou une famille de clés : `lire_cles(session, cles, prefixes=…)`) — pas un `select` sur la table dans un routeur, jamais la table entière pour quelques clés (🔒 `test_config_site_lue_par_cles.py`, #3436) |
| savoir **à qui part « une copie à moi »** | `utils/copie_auteur` — l'auteur de l'objet, pas celui du message |
| lier des affaires entre elles | `utils/affaires_liees` — un lien ne révèle rien qu'on ne puisse lire |
| fusionner des affaires à la clôture | `utils/fusion_affaires` (le geste) ; ce que le carnet et les moyennes en lisent : `utils/affaire_absorbee` (`pas_absorbee`, `ouverture_effective`) |
| relever une **réponse par courriel** | `utils/courriel_entrant` (le jeton) ; du MIME au texte : `utils/courriel_decodage` |
| lire un **classeur Excel d'import** | `utils/import_xlsx` — écrit une fois pour les trois imports ; en **produire** un : `utils/export_xlsx` (`Feuille`, `classeur`, `reponse_classeur`) — un texte n'y est jamais une formule ; au format d'un import : `utils/export_imports`, `utils/etat_descriptif_export`, et une colonne d'import qui change y change aussi (🔒 `test_export_imports.py`) |
| **chercher** un texte libre (tous les mots, sans accents) | `utils/recherche_affaires` (`termes`, `contient_tous_les_mots`) — sur ce que le lecteur VOIT seulement : un compte de résultats est une information |
| comparer deux **noms de personnes** | `utils/rapprochement_noms` ; celui que le **fichier des lots** donne à un lot passe d'abord par `utils/vente_depuis_fichier` : périmé après une vente, il rattacherait l'ancien copropriétaire (🔒 `test_vente_depuis_fichier.py`, #4128) |
| dire qui a **lancé une tâche planifiée** | `utils/declenchement` — un vocabulaire, un geste |
| le **libellé d'un étage** | `utils/etages` (et non `dates_fr`, qui ne parle que de dates) |
| la **nature d'un lot** (logement, cave, parking…), « est-ce une annexe ? » | `utils/designation_lot` — jamais `lot.nature` lu en direct (#2212) |
| les **périmètres d'un lot** (situé dans, desservi par) | `utils/perimetres/lots` (`deriver`, `rederiver`) ; leur lecture groupée : `utils/lecture_lots` |

Côté front, les familles équivalentes (composants `Section*`, `Onglet*`,
`Formulaire*`, `#lib/table-statuts`, `#lib/types-acces`) sont routées dans
`svelte-patterns`.

### 7. Checklist finale

- [ ] Modèle dans `app/models/<domaine>.py`, importé par `models/__init__.py` — jamais `core.py`
- [ ] Pas de colonne `actif` : l'archivage se déclare dans `utils/archivage.REGLES`
- [ ] Schémas dans `schemas_<domaine>.py` s'ils sont partagés, à côté du routeur sinon, à
      côté de l'utilitaire qui les calcule s'il y en a un (§2)
- [ ] Migration `NNNN_slug.py` au bon numéro ; colonne neuve nullable ou avec `server_default`
- [ ] Routeur monté (`main.py` ou `__init__.py` du paquet), routes fixes avant routes à paramètre
- [ ] `ou_404` et `model_dump()` — ni `session.get` + 404, ni `.dict()`
- [ ] Client dans le module de domaine de `front/src/lib/api/`, type dans `types.ts`
- [ ] Dates affichées via `dates_fr.py` (pas de `%B`/`%A` dans `api/app/`)
- [ ] ⚠️ Dans un paquet, les routes à segment **fixe** s'incluent AVANT celles à paramètre
      (`/admin/imports/{id}` avant `/admin/{type}/{id}`) : FastAPI retient la première qui
      correspond (#1151, 🔒 `test_routes_masquees.py` pour `acces`) ; un routeur que personne
      ne monte est refusé par `test_routeurs_montes.py`
- [ ] Le client **rend le type** de ce que le serveur renvoie, déclaré à côté de lui — jamais
      `any` qu'un écran retype (`npm run lint:types-locaux`, ESLint `no-explicit-any` en
      erreur sur tout le front) ; un champ dont le nom est une donnée se lit par `champDe`
      (`#lib/utils`) ; une **adresse** (téléchargement, `src` d'image) vient aussi du client
      (`documents.downloadUrl`), aucune chaîne `/api` dans un écran (`npm run lint:client-api`)
- [ ] `cd api && ruff format .` (Ruff épinglé dans `ci.yml`, largeur 100, migrations exclues
      par `api/ruff.toml`). Une ligne coupée emporte son `# noqa` : rejouer le contrôle tel que
      la CI le passe — `bash scripts/poste/rejouer-ci.sh lint-backend` —, jamais un `ruff check`
      nu (#1603). Une comparaison SQLAlchemy (`Model.actif == True`) garde `# noqa: E712` —
      jamais `is True`, qui vide le filtre sans un mot
- [ ] `cd api && pytest tests/<fichiers du lot> -q`, puis `bash scripts/poste/rejouer-ci.sh`

---

## Sommaire — les annexes

Cette skill passait 590 lignes (#2910). Les portes uniques (§0) et les règles du gabarit (§1 à §7) restent ici ; le code de départ du gabarit, §8 et §9 sont en annexe (#3191).

| Annexe | Ce qu'elle porte |
|---|---|
| `GABARIT.md` | le code de départ des §1 à §5 (modèle, schémas, migration, routeur, client) |
| `CONVENTIONS.md` | §8 — conventions du backend : les portes uniques, le détail (§0 en garde la liste courte) |
| `TESTS.md` | §9 — tests de l'API : ce que la suite pytest tient |

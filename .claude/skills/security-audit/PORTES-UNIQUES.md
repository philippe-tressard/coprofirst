# Security Audit — annexe : §11, les portes uniques de sécurité, le détail

> Annexe de [`SKILL.md`](SKILL.md) (#3905) : « security-audit §11 » mène ici.
> `api-scaffold` §0.3 en garde la liste courte.

Venu de `CLAUDE.md` (#2709). Une règle de sécurité s'appelle par sa porte ; le test nommé
refuse la copie.

- **Réglages** (#2055) : `PUT /config` n'écrit qu'une clé DÉCLARÉE dans `utils/reglages`
  (par onglet, familles lues sur leurs registres). Une clé inconnue, réservée au serveur
  (`llm_<usage>_reference`) ou dotée d'une route dédiée est refusée, et la requête n'écrit
  rien. Une clé n'appartient qu'à UN onglet, un bouton n'enregistre que son onglet (#2057,
  `configSite.ECRIVAINS`). Le nom de la résidence n'a qu'une source, `site_nom` (#2056).
  🔒 `test_reglages_liste_blanche.py` (lit aussi les charges du front). **Qui règle quoi** :
  `docs/carte-reglages.md`, GÉNÉRÉE par `python scripts/ci/carte_reglages.py --ecrire` depuis
  `utils/reglages_carte` — jamais éditée ; 🔒 `test_carte_reglages.py` échoue si le document
  diffère, si l'accès déclaré n'est pas la dépendance que la route prend (#2061), ou si une
  variable de `Settings` n'a pas de thème. **Un réglage écrivable est LU** : 🔒
  `test_reglages_lus.py` (#2059).
- **Jetons** (#1389) : rafraîchissement, mot de passe oublié, vérification d'adresse se
  stockent par leur empreinte, `auth/empreinte_jeton.empreinte` (HMAC avec `SECRET_KEY`), à
  l'écriture ET à la recherche ; le brut ne vit que dans le cookie ou le lien. Changer
  `SECRET_KEY` ferme toutes les sessions et invalide les liens — voulu.
  🔒 `test_jetons_empreinte.py`.
- **Le compte d'une adresse** (#1550) : `auth/adresse_compte` — `compte_par_adresse`
  (insensible à la casse et aux espaces) et `normaliser_adresse`, la forme sous laquelle une
  adresse s'écrit ET se cherche. 🔒 `test_adresse_compte_source_unique.py`.
- **Changer l'adresse d'un compte est une DEMANDE** (#1549) :
  `utils/verification_adresse.demander_changement_adresse`, pour le profil comme pour
  l'administrateur — mot de passe de qui agit, lien à la nouvelle adresse (jeton de
  l'inscription, avec `nouvelle_adresse`), avis à l'ancienne, qui reste celle du compte
  jusqu'au clic, journal. 🔒 `test_changement_adresse.py` (refuse aussi `x.email = …` hors de
  la confirmation du lien).
- **Journal de sécurité** (#1040, #1548, #2941) : tout geste de `GESTES_SENSIBLES` (la table,
  avec la raison de chacun, `api/tests/aides_gestes_sensibles.py`) appelle
  `utils/journal_securite.journaliser_securite`, jamais un `logger` local ; l'export complet de
  la copropriété laisse sa ligne. **Jamais de donnée personnelle dans une ligne de journal** — un
  identifiant, jamais une adresse, un mot de passe ou un jeton, même tronqué (#777). Niveau
  `WARNING`, jamais `ERROR` : le point 6 du pré-check compte les `ERROR`/`CRITICAL`
  (`MOTIF_ERREURS_API`). 🔒 `test_journal_securite.py` (la table se vérifie contre ce que le CODE
  émet : toute fonction de `app/` qui appelle `journaliser_securite` y est déclarée, et l'inverse ;
  le relevé des écritures sur un compte lit tout `app/`, portes d'écriture et écritures sans ligne
  déclarées ; refuse un code absent de `_NIVEAUX`, et la donnée personnelle chez les appelants).
  **Exception déclarée** (#2973, arbitrée par Philippe le 23/11/2026) : au premier démarrage, le
  seed écrit dans le journal du CONTENEUR les mots de passe temporaires des deux comptes initiaux
  — la seule voie de la première connexion ; leur changement forcé : #3019.
- **Portes de lecture et de refus** — le cookie d'accès ne se lit qu'à `auth/deps.py`
  (🔒 `test_lecture_jeton_acces_source_unique.py`) ; « un externe ne contribue pas » s'écrit
  `deps.exiger_non_externe` (🔒 `test_refus_externe_source_unique.py`) ; « quels bâtiments sont
  les siens », `utils/mes_batiments.batiments_de_l_utilisateur` (🔒 `test_regle_acces_source_unique.py`) ;
  le profil d'accès d'un document, `visibility.profil_admet` (🔒 `test_profil_acces_source_unique.py`).
- **HTML d'un utilisateur côté serveur** (#2150) : `utils/html_sur` (`nh3`, liste blanche de
  `#lib/sanitize.ts`). Le corps d'un courriel s'échappe ; un champ riche y entre par
  `html_riche(…)` ou `| safe`, redéfini pour assainir. 🔒 `test_html_sur.py` (charge hostile
  dans chaque variable de chaque modèle ; `Markup(x)` refusé hors de la porte).
- **L'expéditeur d'un courriel reçu** (#4236) : lu une fois, sur l'en-tête brut
  (`utils/courriel_expediteur`), par `courriel_authenticite.verifier_expediteur`, qui le rend
  avec son verdict (`Authenticite.expediteur`) ; les en-têtes que la relève transmet ne le
  portent plus. Un message qui ne désigne pas UN expéditeur est refusé, le motif au journal.
  🔒 `test_courriel_expediteur.py` (aucun autre module ne nomme l'en-tête, exceptions
  déclarées dans `AUTRES_EMPLOIS`).
- **Courriel reçu lu par le modèle** (#2369) : `utils/ia_courriel.lire_un_courriel` cadre le
  texte et ajoute une consigne de non-obéissance que l'administration ne retire pas ; sa sortie
  se juge par `sortie_conforme` (aucun mot absent du courriel, aucune marque du cadre, pas plus
  long), sinon le texte nettoyé sans IA entre. Elle ne rend que du texte : ni envoi, ni
  diffusion, ni statut. Un usage neuf s'ajoute à `USAGES_QUI_LISENT_UN_COURRIEL`, un cas piégé à
  `ia_courriel_corpus.CORPUS`. 🔒 `test_ia_courriel.py`. Le **canari** (`utils/canari_ia`, 05:40)
  passe un cas du corpus par la porte de la relève (`reponse_courriel.lire_et_juger`) ; le
  contrôle de 06:00 dit modèle qui obéit, porte percée, ou INCONNU. 🔒 `test_canari_ia.py`.
- **Les jetons d'APPAREIL** (#2771, #3182) : UN mécanisme, trois portées — « avertissement » (le téléphone enregistré, `GET /appareils/avertissement` seul, #4053 : la ligne part avec son appareil, en base), « montre » (le compte, `GET /notifications`
  seul, émis par le téléphone connecté, `POST /montres`) et « tv » (le compte, ses LECTURES par `deps.lecteur_du_compte`,
  moins sa retenue — ni vote ni texte d'une personne, ni question au règlement d'une autre, ni notes d'un contrat ; la liste fait foi dans `Portee.retenues` par `deps.projeter_pour_l_appareil`, #3390 #3417
  —, appairée par RFC 8628 et confirmée depuis le profil, `POST /televisions`) ; montre et TV écrivent leur mesure
  d'audience, rattachée au compte (`deps.utilisateur_ou_anonyme`, #3195). La table des routes ouvertes vit dans
  `auth/jetons_appareil.PORTEES` ; `deps._appareil_autorise` est la seule porte qui lit `Authorization: Bearer` (schéma
  `JetonAppareil` du contrat) et la relit sur le chemin DEMANDÉ, défaut fermé (route ou portée inconnue → 403). Empreinte,
  échéance (fixe pour la montre, glissante pour la TV, seule dont la lecture se note), rotation et purge y sont communes. Une montre tombe
  avec l'empreinte du compte, `revoquer_sessions` et le compte ; une TV, par son retrait, `revoquer_sessions` et le
  compte, jamais à la déconnexion (`auth/jetons_tv`). L'écran de hall (#2770, portée « écran ») est COUPÉ (#3183) : lignes
  archivées, routes au contrat tant que la 1.2 circule, 401 par `deps.ecran_de_hall_coupe`. Ouvrir une route à un appareil
  = une ligne de la table. 🔒 `test_jetons_appareil.py` (toutes les routes × chaque portée, câblage, porte relue),
  `test_televisions.py` (reçu = téléphone moins la retenue, `CHAMPS_D_UNE_PERSONNE`), `test_retenues_appareil.py`,
  `test_television_sondage.py`, `test_jetons_montre.py`, `test_jeton_avertissement.py`, `test_ecrans.py`.
- **L'app qui se connecte par le navigateur** (#3905) : `auth/remise_app`, trois routes sous `/auth/app`. Le navigateur
  reçoit un CODE (60 s, un usage, stocké par son empreinte), jamais une session ; il ne s'échange qu'avec le secret dont le
  défi portait le condensé (`auth/pkce`). Un refus consomme ; un code présenté deux fois ferme la session qu'il a ouverte ;
  `revoquer_sessions` emporte ceux en attente. Vérifier une passkey : `passkeys.eprouver` seule. L'adresse de retour est une
  constante du serveur. 🔒 `test_connexion_app.py`, `test_connexion_app_code.py`, `e2e/connexion-app.spec.ts`.
- **La signature d'une INSTALLATION** (registre, #2953) : ni session ni jeton d'appareil — les
  envois qu'une installation signe (inscription, bail, rapport, notification ou signalement relayés) passent
  par `registre/gardes` : `lire_contrat` (taille, contrat, version) puis `exiger_signature`, dans
  l'ordre que chaque point spécifie. 🔒 `test_signature_registre_source_unique.py` (appelants de
  `signature.verifier` déclarés, chaque route de `app/registre/` atteint la porte).
- **Leurres** (#2365) : registre `utils/leurres` (`ROUTES_LEURRES`, `EVENEMENTS_LEURRES`) ;
  leurs VALEURS (`LEURRE_ADRESSE`, `LEURRE_CLE_MAINTENANCE`) ne vivent que dans le `.env` du
  nœud, jamais dans le dépôt. Une connexion leurre rend le refus ordinaire et journalise
  `connexion_leurre` / `cle_maintenance_leurre` (S6 → FAIL) ; Caddy sert un faux fichier sur les
  routes leurres. 🔒 `test_leurres.py` (`Caddyfile`, compose et `lib-audit-acces.sh` confrontés
  au registre).
- **La clé du bridge ne part que vers le bridge** (#2151) : `whatsapp_api_url` se lit par
  `whatsapp.adresse_du_bridge` (service Compose ou conteneur, un port), vérifiée à l'écriture ET
  à chaque usage. 🔒 `test_adresse_bridge.py`.
- **Conteneurs durcis** (#2368) : `<<: *conteneur_durci` dans `docker-compose.yml` — aucune
  capacité hors `cap_add` (chacune déclarée avec sa raison dans le compose ET dans
  `CONTENEURS_DURCIS` de `lib-audit-conteneurs.sh`), `no-new-privileges`, racine en lecture
  seule (on n'écrit que dans un volume ou un `tmpfs`). Un service neuf s'y range ou se déclare dans `CONTENEURS_NON_DURCIS` avec son ticket
  (vide depuis #2429). PostgreSQL tourne sous `postgres` (`user:`), sans capacité : sa configuration ne
  prend effet qu'à la recréation de la base (bascule de nuit, reconstruction), chaque chemin
  éprouvé sur le banc du standby avant de la changer. Caddy sert sous `caddy` (uid 10002), sans
  capacité, :80 par le sysctl de son espace réseau, sur des volumes NEUFS (`caddy_donnees`,
  `caddy_configuration`, `caddy_journal`, #2430) — rendre à `caddy` les volumes écrits par root
  casserait le retour à l'image d'avant. Une commande dans l'API prend `-u app` (`docker compose
  exec -u app api python …`), un `run --entrypoint` aussi (#2546) ; celle qui écrit chez qui
  lance le script prend son compte (`-u "$(id -u):$(id -g)"`). 🔒 autotest de S4
  (`--selftest`), `test_conteneurs_non_root.py` (`DESCENTE`, `EXCEPTIONS_COMPTE`).
- **Téléversement**, compléments au §3 : un type indéterminé (vide,
  `application/octet-stream`) se déduit de l'extension dans la famille, puis la signature
  tranche (`type_annonce`, #2389, 🔒 `test_televersement_type_indetermine.py`) ; s'il reçoit
  deux familles, un routeur laisse `famille_du_fichier` choisir. Un fichier reçu se lit par
  `lire_fichier_recu` (au plus le plafond + 1 octet, #2164) ; chaque famille a un appelant
  (#2156). Une pièce jointe ne cite que `photos.DOSSIERS_DES_PIECES_JOINTES`, et la
  conservation ne retire pas un fichier qu'un autre objet cite (#2157).
- **Aucune image ne se décode dans le process de l'API** (#2396) : Pillow et ses bibliothèques C ne vivent que dans
  `utils/images_moteur`, exécuté dans un enfant `spawn` par `utils/process_isole` ; la porte, `utils/images`, le nomme
  sans l'importer. Une image versée comme document ne garde que ce qui l'affiche (`images.sans_metadonnees`, 🔒
  `test_images_metadonnees.py`) ; celles d'avant se comptent (`commentaires_photos`) et se nettoient à blanc par
  défaut, en arrière-plan (`POST /admin/maintenance/images`, `nettoyage_images`), sur l'accord écrit de l'administrateur. La maintenance hebdomadaire ne fait que COMPTER (`POST /admin/maintenance/compte-images`, à clé, sans décoder). La relève des courriels n'ouvre aucune image avant d'avoir autorisé l'expéditeur
  (`courriel_pieces_jointes.retenir`). 🔒 `test_images_hors_process.py`, `test_courriel_pieces_jointes.py`.
- **Un fichier servi (`/uploads/*`) se lit par son PORTEUR** (#2154) :
  `utils/visibility/fichiers.exiger_fichier_lisible`, appelée par `/auth/verifier-acces`
  (`forward_auth` de Caddy) et par la route de l'installation commune. Le fichier se lit si
  l'un des objets qui le citent (`PORTEURS`) se lit par son prédicat ; sans porteur, par son
  auteur seul (`FichierRecu`) ; avatars, résidence et logo par toute session (`TOUTE_SESSION`) ;
  un dossier hors de `DOSSIERS_SERVIS` (la racine comprise) : refusé à tous (claude-config#637).
  Une colonne qui cite un fichier se nomme dans `photos.COLONNES_DE_FICHIERS` et a son porteur.
  🔒 `test_acces_fichiers_porteur.py`.
- **Un fichier se situe par `utils/stockage`** (#1748) : `stockage()` — `chemin(clé)`,
  `fichier_de_url("/uploads/…")`, `url(clé)`. Le fichier d'une ligne se lit par `cle_de(ligne)`,
  `fichier_de(ligne)`, `supprimer_de(ligne)` et s'écrit par `**colonnes(clé)` : la ligne garde
  sa CLÉ (`fichier_cle`, `pdf_cle`), jamais un chemin (#1816). L'écriture du stockage n'est
  appelée que par `enregistrer_fichier_recu` et les fichiers produits déclarés
  (`ECRIVAINS_DU_STOCKAGE`). Le service reste à Caddy. 🔒 `test_cle_des_fichiers.py`,
  `test_stockage_source_unique.py`, `test_televersement_source_unique.py`.
- **Un fichier envoyé que rien ne cite** : `utils/fichiers_non_rattaches` le relève chaque nuit (05:20)
  sans rien effacer, puis `utils/effacement_non_rattaches` les efface : seule porte, chaque fichier rejugé
  juste avant, sauvegarde récente exigée, plafond par nuit, tout doute arrête, hors de la référence rien.
  La citation se cherche dans TOUTE la base (`utils/valeurs_de_la_base`, partagé avec
  `rangement_racine`) ; une lecture impossible rend INCONNU, sans liste. Une colonne neuve au nom de fichier
  se déclare dans `photos.COLONNES_*`, sinon dans `NE_CITENT_PAS`. 🔒 `test_fichiers_non_rattaches.py`,
  `test_effacement_non_rattaches.py`.
- **Un compte que le client désigne** (#2861) : une route ouverte aux résidents qui le lit pose une question de visibilité (`masquage.auteur_lu_par`) ou se déclare ; sinon, la réponse d'un compte absent. 🔒 `test_compte_designe_par_le_client.py`.
- **Le locataire d'un bail** (claude-config#656) : `creer-multi` et `PATCH /baux/{id}` n'acceptent qu'un compte que la recherche ouverte au bailleur rendrait — `auth/appartenance.est_locataire_designable` (et sa clause, `clause_locataire_designable`, que la recherche et ses suggestions lisent) ; hors de ce périmètre, la réponse d'un compte absent. Le locataire déjà porté par le bail reste admis à la correction. Limite : `LIMITE_RECHERCHE_DE_PERSONNES`. 🔒 `test_bail_lot_du_bailleur.py`, `test_compte_designe_par_le_client.py`, `test_limites_debit_auth.py`.

#### Les dépendances d'auth : ce qui n'est pas fondu, et pourquoi
Les règles d'appartenance d'`auth/appartenance.py` ne sont pas réunies en une fonction : le
bail d'un bailleur refuse en 403 et admet le CS ; l'accès d'un porteur refuse en 404 sans
l'admettre ; l'aidant d'une délégation refuse en 403 sans l'admettre. Trois combinaisons pour
trois règles ; ce qu'elles gagnent est un lieu. 🔒 `test_appartenance_source_unique.py`. La
délégation est en lecture seule depuis #1534 (`utils/delegations_actives`) ; `get_acting_user`
n'avait jamais été prise par une route. 🔒 `test_autorisation.py` refuse une dépendance qu'aucune
route ne prend ; `npm run lint:en-tetes-lus`, un en-tête posé par le front qu'aucune route ne lit.

#### La portée : les routes MONTÉES, trois dispenses (#2911, #2942)
`test_autorisation.py` lit les routes MONTÉES et les dépendances que FastAPI leur résout, reconnues
par l'objet de `deps.py` — pas le texte d'`app/routers/`, où douze routes lui échappaient. Une route
sans dépendance est publique (`_PUBLICS_ASSUMES`), à clé partagée (`_AUTHENTIFIES_PAR_CLE`) ou signée
par une installation (`_AUTHENTIFIES_PAR_SIGNATURE`), chaque dispense justifiée et vérifiée dans les
deux sens. Le REFUS « réservé au conseil » s'écrit `deps.exiger_moderateur(user, motif)` ou
`require_cs_or_admin` ; toute autre fonction qui lève 401/403 hors d'`auth/` et d'`utils/visibility/`
se déclare dans `REFUS_DECLARES` avec la règle centrale qu'elle appelle (🔒
`test_autorisation_regles_locales.py`). Le droit passe avant la requête : un corps illisible cède au
refus des dépendances de la route, jamais 422 avant 401/403 (#3559, 🔒 `test_externes_routes_reservees.py`).
Les renvois d'`auth/` et de ces tests mènent à du code qui existe (🔒 `test_renvois_securite.py`).

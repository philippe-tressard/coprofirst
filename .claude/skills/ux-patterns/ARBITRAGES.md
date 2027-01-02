# Registre des arbitrages d'interface — 5Hostachy

Ce qui a été **tranché**, quand, sur quel ticket, **pourquoi**, et ce qui a été
**écarté**. La règle se développe dans `SKILL.md` (le « § » de chaque entrée) ; ce
registre ne dit que la décision, sa provenance et ce qu'elle interdit de refaire.
📖 `standards/12-documentation.md` §4 (le pourquoi, daté) et §5 (journal de décisions).

**Quand l'ouvrir : avant toute modification d'écran, de composant ou de libellé**
(étape 1 de la règle d'uniformisation de `SKILL.md`). La liste, puis la notion :

```bash
grep -n "^### n° [0-9]" .claude/skills/ux-patterns/ARBITRAGES*.md
grep -n -i "<notion>" .claude/skills/ux-patterns/ARBITRAGES*.md
```

**Le registre est scindé par tranche de numéros** (18/12/2026, à son plafond de 700
lignes, #2910) : les n° 1 à 49 vivent dans [`ARBITRAGES-001-049.md`](ARBITRAGES-001-049.md),
les n° 50 à 79 dans [`ARBITRAGES-050-079.md`](ARBITRAGES-050-079.md), les n° 80 à 109 dans
[`ARBITRAGES-080-109.md`](ARBITRAGES-080-109.md), les suivants ici. D'où
l'astérisque des deux commandes. Une tranche se ferme quand ce fichier approche 480 lignes
(un fichier saturé, #3459) ; `lint:arbitrages` les lit toutes (`TRANCHES`).

## Quand une demande défait une entrée

1. **Le dire avant d'agir** : le numéro, la date, le pourquoi. Une demande peut défaire
   un arbitrage — encore faut-il que ce soit su.
2. Si l'utilisateur maintient : **nouvelle entrée** (numéro suivant), l'ancienne passe
   `remplacé par n° X`. **Jamais d'effacement** : elle dit ce qu'on a déjà essayé.
3. Un arbitrage se rend **par l'utilisateur** ; une règle que j'ai dérivée seule se note
   « non dit » ou « règle dérivée », et se rediscute plus librement (`standards/01` §1).

## Le format

```
### n° N · <statut> — <la décision, en titre court>
<date> · <ticket> · <par> · <§ de SKILL.md>
- **Décidé** : ce qui vaut aujourd'hui.
- **Pourquoi** : le constat ou la citation qui l'a fait naître.
- **Écarté** : ce qui a été essayé ou proposé, et refusé (si quelque chose l'a été).
- **Tenu par** : le contrôle qui le fait respecter — ou « aucun garde-fou nommé ».
- **Historique** : les révisions datées (s'il y en a).
```

| Statut | Sens |
|---|---|
| `en vigueur` · `révisé` | s'applique ; pour `révisé`, l'Historique dit ce qui a changé |
| `remplacé par n° X` | **historique** : ne plus l'appliquer, lire le n° X |
| `à arbitrer` | deux entrées, ou la skill et le code, divergent : question pour l'utilisateur |
| `ouvert` | question posée, **non tranchée** — ce n'est PAS une décision |

**Ticket** : `#N` (issue ou PR), `sans ticket` + version, ou `non retrouvé` — jamais un
numéro supposé. **Aucun nom de personne** (dépôt public) : « l'utilisateur ».
**Les n° 1 à 21** sont ceux de l'ancien tableau « Ce qui est tranché » de `SKILL.md`,
cités ailleurs (« arbitrage n° 21 », `CLAUDE.md`). Un numéro ne se réutilise jamais.

🔒 **Garde-fou : `npm run lint:arbitrages`** (`front/scripts/check-arbitrages.mjs`, en CI). Il refuse un titre hors forme,
un statut inconnu, un numéro sauté ou répété, une entrée sans provenance, « Décidé », « Pourquoi » ou « Tenu par »
(sauf `ouvert` et `remplacé`), un `remplacé par n° X` vers une entrée absente, tout « arbitrage n° N » cité dans le dépôt
vers un numéro absent, et un `lint:*` ou un fichier de test de « Tenu par » qui n'existe pas. `--selftest` prouve chaque refus.

---

### n° 110 · en vigueur — Un lot se nomme et se situe pareil dans « Mes lots », les Fiches, les Plans et l'administration
24/12/2026 · #4022 · l'utilisateur · spec `plan-des-lots.md` §6
- **Décidé** : partout, le nom servi (`nom_du_lot`), l'étage complet et le bâtiment qui SITUE le lot (`batiment_situation` : celui de l'acte, sinon celui que sa circulation dessert). « Box » se dit et se filtre comme une nature. Une pièce dessinée pour plusieurs lots ne nomme que ceux de la personne, et l'écran dit que l'emplacement exact n'y figure pas. Un lot pas encore dessiné se lit juste sous le tableau, avant les plans. La fiche d'un lot montre son plan, comme celle d'une personne. L'échelle est sous le dessin, jamais dessus.
- **Pourquoi** : « mets en cohérence les différentes vues Mes lots, CS (Fiches et Plans), Admin » ; « pourquoi ça affiche toutes les caves » sur la fiche d'une personne ; « et pourquoi il n'y a pas son logement ».
- **Écarté** : remplacer `batiment_nom`, que les apps publiées affichent et qui dit l'acte.
- **Tenu par** : `api/tests/test_batiment_du_lot.py`, `api/tests/test_plan_mes_niveaux.py`, `front/e2e/fiches-conseil-plans.spec.ts`, `front/e2e/admin-lots.spec.ts`, `npm run lint:nom-lot`.

### n° 111 · en vigueur — Les photos d'un sous-sol sont au conseil, et l'écran prévient des plaques
24/12/2026 · #3856 · Claude, par délégation (à confirmer) · spec `plan-des-lots.md` §6
- **Décidé** : dans la vue Coupe, l'en-tête d'un sous-sol et la case d'une place portent un appareil photo qui ouvre leurs photos ; « + Photos » sur l'en-tête en dépose, pour le niveau ou une de ses places. Le conseil et l'administration les déposent et les lisent, eux seuls. Avant l'envoi, l'écran demande de cadrer sans plaque ni personne et dit que rien n'est flouté. Un dépôt et un retrait partent aussitôt, un retrait se confirme.
- **Pourquoi** : une plaque est une donnée personnelle. Le bouton est à côté de la case, qui reste le lien vers la fiche ; un bouton de dépôt sur chaque case en aurait fait cent.
- **Écarté** : flouter (une détection qui manque une plaque promet à tort) ; ouvrir les photos à d'autres le jour où le schéma s'ouvrirait ; envoyer la liste entière (l'écran d'un autre effacerait la photo déposée entre-temps).
- **Limite connue** : une place remontée au-dessus du sol garde ses photos et son bouton, mais ne se choisit plus dans la saisie ; on les retire en la remettant au sous-sol.
- **Tenu par** : `api/tests/test_plan_photos.py`, `front/e2e/plan-photos.spec.ts`.

### n° 112 · en vigueur — Chacun lit sa propre fiche, dans « Mes lots & accès »
24/12/2026 · #4026 · l'utilisateur (la fiche, le PDF, l'emplacement, ce qui est retiré) · §15
- **Décidé** : « 🗂️ Ma fiche », cinquième onglet de « Mes lots & accès », ouvert à tout compte : la fiche que le conseil lit de cette personne (n° 103 et Espace CS › Fiches, #3780), mêmes sections, même ordre, même PDF. Le compte vient de la session, jamais de l'adresse ; un membre du conseil y lit la même version que tout le monde.
- **Divergences déclarées** : n'y sont pas le commentaire du conseil sur un badge, l'exception qu'il a décidée, l'auteur d'une modification, « À vérifier » ; le courriel et le téléphone des autres, dont le nom reste ; les liens vers la fiche d'une autre personne ou d'un lot, et « Copier le lien ». La note d'un badge est celle adressée à l'occupant ; les notes d'un bail et d'un objet remis restent au bailleur (#3974) ; les plans taisent les voisins, comme dans « Mes lots », à l'écran et dans le PDF (« dans la partie lot, il manque les plans des lots »), où ne figurent ni les signes ni l'échelle. L'écran et le PDF se disent « document personnel » au lieu de « réservée au conseil syndical ». Restent : suspension de la Communauté, dernière connexion, participation.
- **Limite connue** : ce PDF n'est pas une réponse complète à une demande d'accès aux données personnelles (RGPD) : il ne dit pas ce qui a été retiré.
- **Pourquoi** : « mettre la vue Fiches pour chaque individu et pour lui-même avec le PDF ».
- **Écarté** : « Mon profil », proposé par Claude ; servir la fiche du conseil en masquant à l'écran (les données partiraient quand même).
- **Tenu par** : `api/tests/test_ma_fiche.py`, `api/tests/test_ma_fiche_plans.py`, `front/e2e/ma-fiche.spec.ts`.

### n° 113 · en vigueur — Le lot choisi dans « Mes lots » a sa colonne de charges surlignée, sans clic
24/12/2026 · #4034 · l'utilisateur · §5
- **Décidé** : les pastilles « Lot affiché » désignent le lot partout sur l'écran : sa colonne du tableau des charges (sa part dans chaque bloc au téléphone), sa fiche, son plan. Le surlignage est permanent et suit la pastille ; jamais la couleur seule : la colonne est encadrée, ses valeurs en gras. Il vise le lot, jamais sa nature : deux parkings ont chacun leur pastille et leur colonne. Chez le bailleur, la même rangée, sur tous ses lots et au-dessus du tableau, remplace celle du plan, qui ne listait que les lots dessinés. Un seul lot : rien n'est surligné.
- **Pourquoi** : « faire la même chose que le lien faisait, mais sans avoir à cliquer, seulement en étant positionné sur le bon sous-menu ».
- **Écarté** : le lien « Voir sa colonne dans le tableau des charges » et son surlignage de 2,5 s ; n'afficher que la colonne choisie (on perdrait la comparaison et le total).
- **Tenu par** : `front/e2e/mes-lots-enrichis.spec.ts`, `front/e2e/plan-mon-lot.spec.ts`.

### n° 114 · en vigueur — Qui a la main sur un dossier se lit au pied de sa gouttière
25/12/2026 · #4056 · l'utilisateur, sur maquette (B, parmi trois) · §3
- **Décidé** : au pied de la gouttière d'un dossier, au Fil comme dans Dossiers, une bande dit en petit qui a la main — CS, AG, Syndic, Prestataire — ou l'état final (Résolu, Annulé, Fusionné), dans la teinte de l'état ; l'état en entier au survol. Au téléphone, une capsule au bout de la ligne, qui passe à la ligne si la place manque. Le badge d'état quitte la dernière ligne : à sa place, le ou les prestataires, en toutes lettres, quand le dossier EST chez eux ; désignés mais pas encore saisis, ils n'y sont pas. Une actualité sans suivi n'est chez personne. La date et l'heure quittent la grande taille dans TOUTES les gouttières (leur forme : n° 116) ; le Fil garde l'heure, le jour étant l'intitulé du groupe. Le mot et les noms sont SERVIS (`a_la_main`, `prestataires_en_main`, `utils/qui_a_la_main`).
- **Pourquoi** : « en dernier et en plus petit, pour ne pas trop augmenter la hauteur de la brique » ; « l'horaire n'a pas d'importance particulière ». L'état est déjà la main : le dire deux fois aurait pris la place du nom.
- **Écarté** : A et C, les deux autres maquettes du lien ci-dessous ; le nom du prestataire dans la gouttière (il ne tient pas dans cinq rem) ; une taille de date propre à Dossiers (la gouttière est un seul composant).
- **Limite connue** : « Demandeur » n'est pas montré, aucun état ne le dit.
- **Tenu par** : `api/tests/test_qui_a_la_main.py` (fiche, liste et fil égaux), `front/e2e/main-gouttiere.spec.ts`, `npm run lint:pastilles`.
- **Historique** : maquettes https://claude.ai/artifact/NWpF72pgFnwH8Y7mvgn8DW. Remplace « jour en grand » du n° 19 et « état » du n° 13.

### n° 115 · en vigueur — Un locataire rend un lot, le bailleur est prioritaire, et chacun laisse un commentaire daté
25/12/2026 · #4055 · l'utilisateur (« Immédiat, commenté ») ; Claude (seul logement et dernier lot, lot réattribué, avis au gestionnaire du site), confirmé par l'utilisateur le 25/12/2026 (« Garder les trois ») · amende le n° 105
- **Décidé** : dans « Mes lots », le locataire rend un lot loué avec ou sans bail — « Ce lot ne m'a pas été remis » ou « Je le rends », commentaire facultatif. Effet immédiat, badges compris ; chaque copropriétaire inscrit du lot est averti par la cloche, sinon le gestionnaire du site. Son seul logement ne se rend pas, ni son dernier lot : le départ reste au bailleur ou au conseil. Le bailleur est prioritaire : un lot qu'il réattribue ne se rend plus, et l'écran dit pourquoi ; un lot rendu ou retiré ne revient pas d'office par le fichier du syndic. Le bailleur voit le locataire rattaché sans bail (« Occupé », « sans bail ») et le retire. Bailleur, conseil et locataire ajoutent un commentaire à un bail, terminé compris : signé, daté, lu des trois, jamais modifié. Sans bail, l'historique se lit dans « 📁 Lots rendus ou retirés, sans bail » : aux Archives du bailleur et du conseil, dans « Mes lots » du locataire.
- **Pourquoi** : le rattachement d'office donne au locataire tous les lots de son propriétaire, parking gardé compris ; « un commentaire avec historique daté pour éviter toute contestation ».
- **Écarté** : un retour soumis à l'accord du bailleur ; rendre son seul logement ou son dernier lot (le bail d'habitation fini, les accès perdus d'un clic) ; un commentaire modifiable ou effaçable (il ne prouverait rien) ; retirer d'office les autres locataires quand un bail est créé (un conjoint y perdrait ses accès).
- **Tenu par** : `api/tests/test_retour_lot.py`, `front/e2e/rendre-un-lot.spec.ts`, `front/e2e/historique-bail.spec.ts`.

### n° 116 · en vigueur — La date d'une gouttière tient sur une ligne, l'année sur deux chiffres
25/12/2026 · #4088 · l'utilisateur (la forme) ; Claude (la taille : à confirmer) · amende le n° 114 · §3
- **Décidé** : « 25 déc. 26 » dans toutes les gouttières, au bureau comme au téléphone ; la date entière (« 25 déc. 2026 ») au survol. La date et l'heure prennent le cran `--fs-sm`, celui que le téléphone avait déjà.
- **Pourquoi** : « si tu écris l'année sur 2 chiffres au lieu de 4, tu peux peut-être tenir sur une ligne ». Au cran du texte, sept mois sur douze débordaient de la colonne (« 28 sept. 26 » : 76 px pour 71).
- **Écarté** : élargir la colonne (`--largeur-gouttiere`), qui prendrait la place du titre sur toutes les cartes.
- **Tenu par** : `front/e2e/gouttiere-nature.spec.ts` (les douze mois, dans les deux langues, sous Chromium et WebKit).
- **Remplace** : « 24 déc. » puis « 2026 » sur deux lignes (n° 114).

### n° 117 · en vigueur — Un PDF qui se prépare fait clignoter son bouton, puis s'ouvre
26/12/2026 · #4099 · l'utilisateur (le clignotement, l'ouverture) ; Claude (la boîte quand le navigateur refuse l'onglet : à confirmer) · étend le n° 21 · §3
- **Décidé** : sur tout bouton ou lien qui fait composer un PDF — guide, consignes, fiches, comptes rendus, exports —, le ⏳ de l'assistant clignote à la place de l'icône (`IconeAttente`, que `IconeIA` emploie), le bouton porte `aria-busy`, un second clic ne relance rien, et le PDF s'ouvre. Si l'attente a dépassé le délai où le navigateur accepte un onglet, une boîte « Votre PDF est prêt » l'ouvre d'un clic. Un échec se dit dans un toast. Le manuel en ligne, fichier statique, porte la même règle dans son propre script. ✨ reste à l'IA seule.
- **Pourquoi** : « le faire clignoter comme pour l'AI pour dire à l'utilisateur qu'il est en préparation » ; « il faut que le PDF s'ouvre ». Un PDF demande jusqu'à vingt secondes, et l'onglet blanc faisait recliquer.
- **Écarté** : télécharger le fichier (retenu d'abord, repris le même jour) ; ouvrir l'onglet dès le clic (blanc, il cacherait le clignotement).
- **Hors de la règle** : « Imprimer / PDF » (l'impression du navigateur), l'affiche de hall et les documents déposés, déjà rangés.
- **Tenu par** : `npm run lint:attente-pdf`, `front/e2e/attente-pdf.spec.ts`.

### n° 118 · en vigueur — Une fonction en panne se dit à sa place, elle ne ferme jamais le site
27/12/2026 · #4194 · l'utilisateur · non dit
- **Décidé** : un écran de l'espace connecté qui casse — vieil appareil, exception au rendu — affiche la carte d'erreur à sa place ; le menu reste et les autres écrans s'ouvrent. Un navigateur d'avant le plancher servi (Safari 14.1) lit quoi faire, la page restant là.
- **Pourquoi** : « même si une fonctionnalité [ne marche pas], mettre un message mais pas interdire l'accès ». Un résident sur iPad ancien ne voyait plus que « Le site n'a pas pu s'afficher ».
- **Écarté** : l'erreur rendue par la racine pour tout l'espace connecté, qui emportait le menu. Elle reste pour une adresse inconnue, qui n'a pas de squelette.
- **Tenu par** : `front/e2e/navigateur-ancien.spec.ts`, `npm run lint:navigateurs-anciens`.

### n° 119 · en vigueur — La mesure d'audience se demande : Oui ou Non, de même poids, à l'ouverture du site
27/12/2026 · #4226 · l'utilisateur · §15
- **Décidé** : tant que le compte n'a pas répondu, une boîte pose la question à l'ouverture du site. « Oui, j'accepte » et « Non, je refuse » ont la même apparence, rien n'est choisi d'avance. Oui : les pages vues portent le compte. Non : plus rien n'est mesuré, et ce qui était rattaché s'efface. Sans réponse : la vue est comptée sans le compte ; fermer la boîte n'est pas répondre, elle revient à l'ouverture suivante. La même question, avec la réponse donnée, est au profil.
- **Pourquoi** : une mesure rattachée au compte demande un accord préalable ; elle se refusait seulement depuis le profil.
- **Écarté** : la mesure anonyme pour tous (les statistiques par personne sont voulues, pour ceux qui les acceptent) ; la seule case « Refuser » du profil ; un bandeau de cookies (le site n'en pose aucun qui en demande un).
- **Complété** (28/12/2026, #4255) : la boîte et le profil disent à quoi sert un Oui, sans presser ; la boîte montre aussi « Vos droits (RGPD) », le texte du profil (`TexteDroitsRgpd`), APRÈS les deux réponses, qui restent visibles à l'ouverture sur un petit téléphone.
- **Moment** (28/12/2026, #4255) : la boîte ne vient plus dès la première connexion mais à une visite d'un autre jour (à Paris), une seule fois. Fermée, elle ne revient plus — au lieu de « à l'ouverture suivante » ci-dessus — et le compte reste sans réponse. Le serveur en décide (`telemetrie_question_a_poser`), rien n'est gardé sur l'appareil.
- **Sans le nom** (28/12/2026, #4287) : « Non » ne veut plus dire « plus rien n'est mesuré » mais « compté sans mon nom » (compteurs par jour, rien sous 5) — les réponses deviennent « Oui, avec mon nom » et « Non, anonyme », et la question est reposée une fois à qui avait répondu. Ce qui revient sur « Écarté » ci-dessus : l'anonyme vaut pour qui refuse, pas pour tous. Un « Non » donné à l'ancien texte ne compte toujours rien.
- **Plus tard** (28/12/2026, #4287) : la boîte porte un « Plus tard », discret et hors du groupe des deux réponses ; elle revient à la connexion suivante, ou à une visite d'un autre jour pour qui reste connecté. La croix garde son effet : la question ne revient plus.
- **Tenu par** : `api/tests/test_accord_mesure.py`, `api/tests/test_mesure_anonyme.py`, `front/e2e/accord-mesure.spec.ts`.

### n° 120 · en vigueur — Un lot au seul nom de famille se propose au conseil, il ne s'ouvre plus seul
27/12/2026 · #4231, #4232 · l'utilisateur (« Le conseil confirme », puis « s'il y a une homonymie dans la copropriété, il faut demander l'arbitrage au CS ») · restreint aux badges la règle du 03/08/2026 « un foyer partage ses accès »
- **Décidé** : à la validation d'un compte, un lot dont le fichier du syndic nomme la personne en entier (nom et prénom, « NOM Paul et Marie » compris) se rattache seul. Au seul nom de famille, il se propose, nom du fichier à côté, jamais coché d'avance : dans le formulaire de validation, puis sous les lots de la fiche de la personne. Un lot coché donne tout ce que donne le rattachement automatique, badges compris. Un lien déjà posé ne se retire pas. Homonymie — même nom et même prénom dans deux foyers sans lot en commun — : rien ne s'attribue seul, le conseil choisit en lisant qui d'autre porte ce nom, et ses lots. Badges : un foyer seul avec son nom les partage, quel que soit le prénom du fichier ; si deux foyers portent le nom, le lot de la ligne, puis le nom entier les départagent, sinon la ligne attend dans l'écran des imports (« à préciser », et sa note le dit).
- **Pourquoi** : le fichier ne distingue pas un foyer de deux familles du même nom ; le conseil, si.
- **Écarté** : refuser la validation tant que rien n'est coché — les apps ne montrent pas ces lots ; l'annonce qu'elles affichent dit qu'il en reste à confirmer sur le site.
- **Tenu par** : `api/tests/test_lots_du_nom.py`, `api/tests/test_homonymes.py`, `api/tests/test_badges_a_nom_partage.py`, `front/e2e/lots-du-nom.spec.ts`.

### n° 121 · en vigueur — Télémétrie : « uniques » ne nomme que des personnes ; un cumul porte son nom
28/12/2026 · #4263 · arbitré par délégation (coordination des sessions, Philippe informé) · non écrit dans `SKILL.md`
- **Décidé** : un mois passé se compte en personnes distinctes (`utils/telemetrie_presence`) ; un mois qui ne l'a pas été ne montre que ses vues. Dans « Top pages », en Année et Total, la colonne garde son nombre et s'appelle « Utilisateurs cumulés », expliquée par une infobulle ; en Jour et Mois, « Utilisateurs ».
- **Pourquoi** : un mois affichait plus d'« uniques » que la copropriété n'a de comptes. Par page, rien ne garde au-delà de 30 jours qui a lu quoi : le vrai nombre n'existe pas.
- **Écarté** : retirer la colonne de ces deux vues (une information visible disparaîtrait).
- **Tenu par** : `test_telemetrie_presence.py`, `e2e/telemetrie-nombres-fr.spec.ts`.

### n° 122 · en vigueur — Le stand-by est une pause d'un dossier, pas un état
28/12/2026 · #4298 · l'utilisateur · non écrit dans `SKILL.md`
- **Décidé** : une coche « ⏸ En stand-by » au Suivi d'une Suite, réservée au conseil, avec commentaire et date de reprise obligatoires. Le dossier garde son état et son porteur ; les relances se taisent jusqu'à la date ; tout changement d'état décoche. La dernière ligne dit « ⏸ Stand-by jusqu'au … », au fil comme aux Dossiers. La date de clôture n'en dépend pas. « À confirmer », lui, est un état.
- **Pourquoi** : un dossier en attente n'a pas changé de mains ; un état de plus perdrait qui doit agir.
- **Écarté** : un état « stand-by » dans le cycle.
- **Tenu par** : `api/tests/test_stand_by.py`, `front/e2e/case-montree-charge-envoyee.spec.ts`.

### n° 123 · en vigueur — « À confirmer » : la date de fin est celle du passage
28/12/2026 · #4298 · l'utilisateur (date) ; coordination (apps et lecture) · non écrit dans `SKILL.md`
- **Décidé** : sortir de « À confirmer » vers « Résolu » ou « Annulé » date la fin du jour de la mise à confirmer ; le conseil peut dire aujourd'hui ou un autre jour depuis l'ouverture, et l'Historique écrit la date retenue. Aucune clôture automatique. L'état est servi `proposable: false` et `a_proposer: true` (les apps installées ne savent pas l'envoyer). Une Étude & travaux reste lue des copropriétaires en y entrant.
- **Pourquoi** : on ignore quand les travaux ont été faits ; le passage à confirmer est la date la plus proche connue.
- **Écarté** : dater du jour de la clôture ; refermer la lecture à l'entrée.
- **Tenu par** : `api/tests/test_a_confirmer.py`, `front/e2e/case-montree-charge-envoyee.spec.ts`.

### n° 124 · en vigueur — Un état du suivi se dit par un disque de couleur, jamais blanc
29/12/2026 · #4311 · l'utilisateur (capture) ; coordination (teinte) · non écrit dans `SKILL.md`
- **Décidé** : « À confirmer » prend 🟤, qu'aucun autre état n'emploie. Aucun `emoji:` déclaré dans `front/src` n'est blanc ou creux. Au sombre, le ⚫ d'« Annulé » prend un liseré clair (`LibellePastille`, jeton `--color-lisere-disque-noir`).
- **Pourquoi** : ❔, blanc sur une pastille blanche, ne se voyait pas.
- **Écarté** : ❓ (rouge), déjà la catégorie « Question ».
- **Tenu par** : `npm run lint:pictogrammes`, `front/e2e/correction-suite.spec.ts`.

### n° 125 · en vigueur — Le décor de fête : deux fois plus grand, à 35 % d'opacité
29/12/2026 · #2312 · l'utilisateur (taille, opacité) ; règle dérivée (place du message) · non écrit dans `SKILL.md`
- **Décidé** : le décor couvre 260 px au bureau, 182 px sur mobile, à 35 % pour toutes les fêtes. Son message garde sa taille et sa hauteur, donc à mi-décor.
- **Pourquoi** : demande de l'utilisateur, sans raison donnée ; les maquettes du 29/10/2026 le voulaient à 130 px et 25 %.
- **Écarté** : descendre le message sous le décor doublé — les champs et les cartes le couvraient.
- **Tenu par** : `front/e2e/decor-fete.spec.ts`, `front/e2e/message-fete.spec.ts`.

### n° 126 · en vigueur — « À confirmer » a sa pastille dans le filtre Suivi
29/12/2026 · #4320 · l'utilisateur, sur capture · non écrit dans `SKILL.md`
- **Décidé** : le filtre Suivi dit « Ouvert · En cours · À confirmer · Résolu ». « En cours » réunit À l'AG, Chez le syndic et Chez le prestataire, sans « À confirmer ». Comme les autres, la pastille ne paraît que si un tel dossier est dans la liste.
- **Pourquoi** : un dossier à confirmer attend un constat, pas un traitement ; fondu dans « En cours », rien ne permettait de l'isoler.
- **Tenu par** : `npm run lint:filtre-statuts`, `front/e2e/recherche-affaires.spec.ts`.

### n° 127 · en vigueur — Deux locataires sur un même lot : une hypothèse, jamais un départ d'office
29/12/2026 · #4323 · l'utilisateur (deux hypothèses, départ, historique) ; règle dérivée (délai, repli) · non écrit dans `SKILL.md`
- **Décidé** : dans Espace CS › Comptes & accès, avant « Départs », le conseil voit chaque lot à deux locataires, et l'inscrit qui désigne un logement déjà loué. Même nom de famille : « Même foyer ». Sinon, second nouvel arrivant : « Remplacement probable » ; sinon « À confirmer ». Il confirme le foyer, ou enregistre un départ en disant qui est parti. Les locataires successifs d'un lot se lisent dans Espace CS › Baux › Archives, au conseil seul.
- **Complété le 02/01/2027** (#4485, règle dérivée) : sa réponse se lit dans l'historique du bail ; sur un lot loué sans bail, sous « 📁 Lots loués sans bail : décisions du conseil », à côté des lots rendus du n° 115 et jamais parmi eux — le bailleur et le conseil aux Archives, le locataire de la ligne dans « Mes lots ».
- **Pourquoi** : le second restait sans lot, ou partageait les badges d'un locataire parti, sans que personne ne le sache.
- **Écarté** : un départ enregistré d'office (il retire un lot et des badges) ; deviner le logement d'un propriétaire qui en a plusieurs.
- **Conservation** : le bail écrit au départ d'un locataire qui n'en avait pas s'efface trois ans après, avec son historique (`purge_historique_bail`) ; un vrai bail reste.
- **Tenu par** : `api/tests/test_second_locataire.py`, `api/tests/test_second_locataire_depart.py`, `api/tests/test_historique_sans_bail.py`, `front/e2e/seconds-locataires.spec.ts`, `front/e2e/rendre-un-lot.spec.ts`.

### n° 128 · en vigueur — Le liseré d'un urgent est deux fois plus épais que les autres
29/12/2026 · — · l'utilisateur · non écrit dans `SKILL.md`
- **Décidé** : la carte d'un dossier ou d'une actualité urgente porte un liseré rouge de 8 px, le double de celui des autres cartes (4 px), au Fil comme dans Dossiers, sur le site et dans les apps. La règle est un rapport (`calc(2 * var(--lisere-carte))`), posé une fois dans `normes.css`. Quand il paraît reste au n° 93.
- **Pourquoi** : attirer l'attention ; à épaisseur égale, seule la teinte distinguait l'urgence.
- **Tenu par** : `front/e2e/epingle-urgence-deux-rendus.spec.ts`.

### n° 129 · en vigueur — L'urgence de l'accueil est une carte du fil, lue une seule fois
29/12/2026 · #4331 · l'utilisateur, sur capture ; règle dérivée (la quatrième urgence) · §3
- **Décidé** : le bandeau « 🔴 Urgence » rend ses dossiers par la carte du fil (`FluxCard`) — date, classement, suites, qui a la main, pastilles, auteur —, comme le bandeau « Épinglé ». Les deux sont un seul composant, `BandeauRegistre` : seuls l'intitulé et la teinte diffèrent. Ce qu'un bandeau montre ne revient pas dans le fil (`repartirParRegistre`) ; au-delà de trois, l'urgence que le bandeau ne montre pas y reste, même sous « Ce qui me concerne » (`chronologieSelonPortee`) , et quel que soit son âge : une urgence ne se filtre ni ne vieillit.
- **Pourquoi** : le même dossier ne disait ni sa date, ni son auteur, ni son numéro dès qu'il devenait urgent, et il se lisait deux fois sur la page.
- **Écarté** : ôter du fil tout le registre « urgent » — la quatrième urgence ne paraîtrait nulle part.
- **Remplace** : le cadre d'urgence, lien direct vers le dossier (#779) : la carte se déplie, comme toutes celles du fil, et son corps porte le lien. Le gras d'une actualité urgente (24/10/2026) se lit dépliée.
- **Tenu par** : `front/e2e/urgences-accueil.spec.ts`.

### n° 130 · en vigueur — Un dossier urgent reste dans « Urgence » jusqu'à sa clôture
29/12/2026 · #4339 · l'utilisateur, sur capture (la règle) ; règle dérivée (la quatrième urgence épinglée) · §3
- **Décidé** : au bandeau « 🔴 Urgence » de l'accueil, un dossier urgent reste, suites comprises, jusqu'à sa clôture ou au retrait de « Urgent » — et quel que soit son âge : il échappe à la fenêtre du fil. La règle est servie (`utils/registre_fil`), le site et les apps la lisent. Une urgence que le bandeau plafonné à trois ne montre pas prend le bandeau « 📌 Épinglé » si le conseil l'a épinglée, sinon elle reste au fil (n° 129).
- **Pourquoi** : la première suite l'en sortait ; un accusé de réception du syndic y suffisait, le problème entier.
- **Écarté** : ne l'en sortir qu'au premier changement d'état — un dossier pris en charge n'est pas un problème réglé ; garder la règle de #3169.
- **Tenu par** : `api/tests/test_registre_fil.py`, `api/tests/test_registre_fil_http.py`, `front/e2e/urgences-accueil.spec.ts`.

### n° 131 · en vigueur — L'accueil d'un arrivant part au groupe d'office, et le conseil le confirme
29/12/2026 · #4342 · l'utilisateur ; règles dérivées (l'étage, l'arrivant qui se déclare seul) · §15
- **Décidé** : partout où le conseil accueille un arrivant — validation d'un compte (« Nouvel Arrivant » cochée), « Accueil nouvel arrivant », Baux —, la case « Partager sur le groupe » est cochée d'avance (`BienvenueAuGroupe`) ; il confirme en validant, ou la décoche. Le serveur n'envoie que ce qu'on lui demande. Le groupe lit le nom et le bâtiment, jamais l'étage ni l'ancien occupant. Une fois par personne (`bienvenue_groupe_le`). À l'inscription, « Emménagez-vous dans la résidence ? » se lit sans déplier et dit ce que « Oui » déclenche.
- **Pourquoi** : « assure-toi qu'à l'inscription le message de nouvel arrivant est clair (emménagement) » ; « envoie aussi le message de bienvenue sur le WhatsApp (par défaut et à confirmer par le CS) ».
- **Limite connue** : qui se déclare seul au profil n'est annoncé que dans l'application ; le conseil l'annonce au groupe par « Accueil nouvel arrivant », qui rejoue aussi les autres envois.
- **Remplace** : au n° 99, la case décochée par défaut et « le groupe coché d'office » écarté ; à l'inscription (#4130), le bloc replié.
- **Tenu par** : `api/tests/test_bienvenue_groupe.py`, `front/e2e/arrivee-declaree.spec.ts`, `front/e2e/bienvenue-locataire.spec.ts`.

### n° 132 · en vigueur — L'intervenant se désigne aussi en Accès & accueil et en Nuisance
29/12/2026 · #4344 · l'utilisateur ; règle dérivée (le contrat, le motif affiché) · non écrit dans `SKILL.md`
- **Décidé** : le conseil désigne un prestataire sur un dossier du bâti, d'« Accès & accueil » ou de « Nuisance & propreté », à la création, à la correction et par une Suite. Le contrat, dans la même section, le suit. L'Équipement et le carnet d'entretien restent au bâti seul. Ailleurs (Question, Bug, Actualité), la section est éteinte, et son motif ne parle plus du liseré doré.
- **Pourquoi** : une entreprise intervient aussi sur une étiquette de boîte aux lettres ou un encombrant ; un dossier « Chez le prestataire » ne pouvait pas dire lequel.
- **Conséquence** : ces dossiers entrent au bilan et aux avis du prestataire, qui comptent toutes ses affaires (#1646).
- **Remplace** : « l'intervenant, au bâti seul » (23/09/2026, #1092), jamais inscrit ici.
- **Tenu par** : `api/tests/test_intervenant_affaire.py`, `api/tests/test_categories_ticket_concordance.py`, `front/e2e/intervenant-hors-bati.spec.ts`.

### n° 133 · en vigueur — La liste des baux se cherche, nomme le bailleur, et se plie par locataire puis par lot
30/12/2026 · #4364 · l'utilisateur ; règles dérivées (l'élément seul, la portée, le bail terminé) · §3 Règles
- **Décidé** : Espace CS › Baux montre un bandeau par locataire (`SectionPersonneBaux`), son bailleur à côté de son nom, et dedans un bloc par lot ; un seul ouvert à chaque étage (n° 17). La recherche porte sur le locataire, le bailleur, le lot, l'e-mail et le téléphone, et garde tous les lots de la personne trouvée. Le bailleur vient de son compte, sinon du fichier des lots ; inconnu, l'écran le dit.
- **Règles dérivées** : une section ou un lot SEUL s'ouvre sans clic (`ouvertOuSeul`) ; replié n'est pas détruit, sauf « Terminer », qui se désarme ; un bail terminé sans bailleur enregistré n'en nomme aucun, le lot ayant pu être vendu. « Gestion locative » du bailleur se plie aussi, sans recherche ni bailleur ; « Mes lots » du locataire reste ouvert (écart au n° 105 : il n'a que ses lots).
- **Pourquoi** : « ajouter le nom du bailleur (qui manque à côté du locataire) », « une section principale est dépliée à la fois ». **Écarté** : des sections par bailleur.
- **Tenu par** : `front/e2e/baux-sections.spec.ts`, `api/tests/test_bailleur_nomme_au_conseil.py`, `npm run lint:accordeon`.

### n° 134 · révisé — Une clé, un matériel : une carte, et un seul geste en avant
30/12/2026 · #4362 · l'utilisateur (« efficace, rapide et donc à jour » ; clés et matériel ensemble, consommables en attente) ; règles dérivées (le geste, l'étiquette) · non écrit dans `SKILL.md`
- **Décidé** : Espace CS › « Matériel & clés » tient les deux natures en une liste filtrée. La carte repliée porte le geste du moment, « Je prends » ou « Je rends », en un appui et sans rien demander (retour attendu sous sept jours). Dépliée, un seul bouton est plein : rendre le mien, sinon prendre, sinon le retour du premier. Pour ajouter, le nom et le rangement suffisent. « En panne » ne s'offre qu'au matériel.
- **Pourquoi** : une liste qui demande une saisie à chaque sortie n'est plus à jour au bout d'un mois.
- **Sécurité** : le QR code d'une clé se colle à son rangement, jamais sur elle — il nomme la résidence ; l'étiquette ne porte que le repère. La cloche ne dit que le repère (« C-03 vous est confié »), jamais ce que la clé ouvre ni où elle se range.
- **Écarté** : un stock de consommables (ampoules) et la file d'attente sans réseau, hors de ce lot ; deux onglets, un par nature.
- **Tenu par** : `front/e2e/materiel-cles.spec.ts`, `api/tests/test_materiel.py`, `api/tests/test_materiel_rappels.py`.
- **Historique** : 31/12/2026, n° 138 : le stock de consommables entre dans la liste, qui se range en un bandeau par type. 31/12/2026, #4436, l'utilisateur : « Qui l'a eu » dit l'heure de la prise et du retour, et qui a enregistré ce retour quand ce n'est pas l'emprunteur (« normalement, c'est l'emprunteur qui redonne ») — `front/e2e/materiel-historique.spec.ts`.

### n° 135 · en vigueur — L'Espace CS rangé en quatre rubriques, sur deux rangées
30/12/2026 · #4363 · l'utilisateur, sur proposition écrite · §4
- **Décidé** : 📥 À traiter (Comptes & accès, Courriels dossiers), 🏠 Lots & occupants (Fiches, Baux, Plan des lots), 🔑 Accès & matériel (Badges & télécommandes, Matériel & clés), 📣 Conseil (Reporting, Annonces Hall, Annuaire) ; le motif du n° 75 (`groupe`, `BarreOnglets`). `/espace-cs` ouvre toujours Comptes & accès, aucune adresse ne change.
- **Pourquoi** : « réorganise les sous-menus car il a beaucoup évolué » — neuf onglets puis dix sur une rangée.
- **Écarté** : trois rubriques (une « Patrimoine » à cinq onglets) ; une seule rangée réordonnée.
- **Tenu par** : `front/e2e/espace-cs-rubriques.spec.ts`.

### n° 136 · en vigueur — Une demande de badge se traite en étapes imposées, au-dessus de la liste qu'elle modifie
30/12/2026 · #4370 · l'utilisateur (maquette validée) ; règles dérivées (l'ordre, le stock non compté) · non écrit dans `SKILL.md`
- **Décidé** : Espace CS › Badges & télécommandes garde sa liste, avec son crayon (conseil) et sa corbeille (administrateur seul), badges en stock compris. Deux blocs s'ajoutent au-dessus, « Demandes à traiter » et « Stock ». Une demande avance dans un ordre imposé — désactiver l'ancien (perte, vol), prendre dans le stock, affecter ici, programmer sur le site de gestion, remettre, facturer — et une seule étape est ouverte. « Refuser la demande » s'offre jusqu'à l'affectation. Comptes & accès, Admin › À traiter et la fiche d'une personne y mènent par « Traiter », sans copie du parcours.
- **Pourquoi** : une demande se perdait entre le badge remis, sa programmation et sa facture ; l'ordre imposé dit ce qui reste à faire. L'utilisateur : « la liste des Vigik et TC doit toujours être éditable comme actuellement ».
- **Le stock est un compte, pas un registre** : un badge en stock est un badge sans détenteur, donc la même ligne que dans la liste. Avant son premier compte, il se dit « À initialiser », jamais 0, et n'alerte personne.
- **Deux commentaires** : celui du demandeur, lu par lui et le conseil ; celui du conseil, lu par lui seul. Aucun ne part dans un courriel.
- **Ce qui part se relit** : la facturation et le stock ne partent au syndic que sur un clic, après aperçu. Le récapitulatif au demandeur surligne le badge remis et ne montre que ses badges à lui.
- **Supprimer une demande** (#4404, 31/12/2026, règle dérivée : la corbeille reste à l'administrateur) : seulement celle d'une personne sans compte, qui demande l'effacement de ses données, et sans badge à terminer. Celle d'un compte part avec lui ; une demande à écarter se refuse.
- **Écarté** : un onglet à part ; une validation du bailleur (il est informé) ; un prix écrit dans la FAQ (réglé en Admin).
- **Tenu par** : `front/e2e/demande-badge-parcours.spec.ts`, `stock-badges.spec.ts`, `demande-badge-resident.spec.ts`, `demande-badge-effacement.spec.ts`, `api/tests/test_demandes_badge_parcours.py`, `test_demandes_badge_courriels.py`, `test_stock_badges.py`.

### n° 137 · en vigueur — Une fiche de l'annuaire dit à quel inscrit elle est liée, et le fait confirmer quand elle change de personne
30/12/2026 · #4386 · l'utilisateur (texte de l'avertissement validé) ; règles dérivées (le nom affiché, le lien retiré) · non écrit dans `SKILL.md`
- **Décidé** : Espace CS › Annuaire écrit « Inscrit lié : Prénom NOM », en lecture comme en modification. Enregistrer une fiche liée dont le prénom ET le nom ont changé ouvre « Fiche liée à un autre inscrit », avec « Revenir à la fiche » et « Garder le lien ». Un seul des deux qui change ne demande rien : c'est une correction ou un nom d'usage.
- **Règles dérivées** : le nom de l'inscrit ne se sert qu'au conseil et à l'administration. Après « Délier », la fiche dit « Aucun inscrit lié » sans citer la règle de rapprochement, qui n'en est pas la raison ; un nom retapé se cherche de nouveau. Le serveur juge l'écart (`lien_a_revoir`), l'écran ne compare rien. Ce qui n'est pas enregistré, ou l'est malgré « Revenir à la fiche », se dit : l'ordre de « Monter » et « Descendre », le lien que seul l'enregistrement a révélé ; « Délier » attend la fin d'un envoi (#4408, 31/12/2026).
- **Pourquoi** : la fiche montre à tous les résidents la photo du compte lié ; réutilisée pour une autre personne, elle gardait celle de la première sans le dire.
- **Écarté** : remplacer d'office un lien posé ; un avertissement sans la phrase sur la photo ; aucun avertissement.
- **Tenu par** : `api/tests/test_liaison_annuaire.py`, `front/e2e/annuaire-lien-inscrit.spec.ts`, `front/e2e/annuaire-ordre-syndic.spec.ts`.

### n° 138 · en vigueur — Matériel & clés : un bandeau par type, et le consommable est un stock
31/12/2026 · #4415 · l'utilisateur, sur deux questions ; règles dérivées (le type seul, le scan, ce qui s'envoie) · non écrit dans `SKILL.md`
- **Décidé** : la liste montre un bandeau par type présent (🔑 Clés, 🧰 Matériel, 💡 Consommables) avec son compte, tous pliés à l'arrivée ; un seul s'ouvre à la fois, 📁 Archives comprises (n° 17), et chaque fiche garde sa carte. Un consommable est un stock décompté : « J'en prends » en retire un en un appui, « Réapprovisionner » en remet ; à zéro, « Épuisé ». Il ne se prête pas : ni retour, ni rappel, ni « Confier à… ».
- **Règles dérivées** : un type seul s'ouvre sans clic, une étiquette scannée ouvre son bandeau et sa fiche. « Réapprovisionner » demande ce qu'on AJOUTE, pas le total : deux personnes qui rangent s'additionnent. Corriger une fiche n'envoie la quantité que si elle a changé ; changée, elle remplace le stock, prises d'entre-temps comprises, et le champ le dit. « J'en prends » garde la date, jamais le nom. « En panne » est refusé à un stock. « Épuisé » a sa pastille de suivi. Un bandeau ne fait défiler la page que si une voisine, en se repliant, l'a déplacé (#4420, 31/12/2026).
- **Pourquoi** : « comme type de matériel : consommable (ampoules, ...) », « des sections pliables par type de matériel ».
- **Écarté** : un seuil d'alerte « À racheter » ; un consommable sans compte ; le premier bandeau ouvert à l'arrivée.
- **Remplace** : au n° 134, la liste à plat et le stock laissé en attente.
- **Tenu par** : `front/e2e/materiel-bandeaux.spec.ts`, `api/tests/test_materiel_stock.py`, `npm run lint:accordeon`.

### n° 139 · en vigueur — Le parc des badges se plie par porteur, et par lui seul
31/12/2026 · — · l'utilisateur ; règles dérivées (les autres tris, la correction) · non écrit dans `SKILL.md`
- **Décidé** : Espace CS › Badges & télécommandes montre une ligne par porteur, avec son compte, toutes pliées à l'arrivée ; dépliée, elle montre d'un coup ses badges ET ses télécommandes. Un seul porteur ouvert à la fois (n° 17). Le pliage vit dans le tableau : les colonnes restent alignées, l'en-tête de tri reste unique.
- **Règles dérivées** : seul le tri « Porteur », celui de l'arrivée, plie ; trier par une autre colonne montre toute la liste, puisque « les derniers modifiés » se lit d'un porteur à l'autre. Un porteur seul à répondre s'ouvre sans clic. Celui dont on corrige un badge reste ouvert, et le badge enregistré se retrouve déplié chez son porteur. Deux porteurs au même nom affiché ont chacun leur ligne : le groupe se fait sur `porteur_cle`, servie, jamais sur le nom (#4424).
- **Pourquoi** : la liste entière faisait défiler tout le parc pour lire ce que détient une personne.
- **Écarté** : un second pliage par type, demandé puis retiré le même jour (« pour tout voir »).
- **Tenu par** : `front/e2e/badges-par-porteur.spec.ts`, `api/tests/test_porteur_cle.py`, `npm run lint:accordeon`.

### n° 140 · en vigueur — Une liste à une seule rangée de pastilles porte sa recherche sur la même ligne
31/12/2026 · #4429 · l'utilisateur, sur capture puis maquette ; règles dérivées (l'aide, les bandeaux, les Archives) · `LISTES.md` §5 bis
- **Décidé** : sur le fil d'activité de l'accueil, la recherche tient sur la ligne « Portée » (`ReglagesUneLigne`) : aux deux tiers de l'espace libre, calée sur le bord droit des cartes. Au téléphone, une loupe ouvre le champ à la place des pastilles et ✕ les ramène. Sans pastille, le champ est seul sur la ligne. Le fil seul : les autres listes gardent la recherche en tête (n° 19), et l'action d'un onglet d'Admin sa rangée (n° 79).
- **Règles dérivées** : l'aide « Cherche dans » ne paraît que dans le champ, par-dessus, pour que la liste ne bouge pas. Un dossier suit la recherche du serveur, toute autre carte ce qu'elle montre. Une recherche se lit à plat, Archives comprises, et le compteur dit les cartes visibles. Les urgences et les épinglés trouvés y reviennent, leur bandeau restant en place : c'est la seule exception au n° 129, et la carte ne se déplie qu'à un endroit.
- **Pourquoi** : « ajouter une recherche sur les 2/3 de l'espace vide en conservant la ligne ».
- **Écarté** : masquer les bandeaux à la frappe (le champ sauterait sous les doigts) ; ouvrir les Archives d'office ; étendre la ligne aux autres écrans.
- **Tenu par** : `front/e2e/recherche-fil.spec.ts`.

### n° 141 · en vigueur — Trois listes de plus se cherchent : FAQ, Courriels dossiers, historique des envois
31/12/2026 · #4428 · l'utilisateur, parmi les écrans proposés ; règles dérivées (ce que lit la recherche, ce qui reste affiché) · §5 bis
- **Décidé** : la FAQ cherche dans la question, la réponse et la catégorie. Les Courriels dossiers et l'historique des envois se cherchent et se filtrent (verdict, statut) sur tout ce qui est conservé, au serveur.
- **Règles dérivées** : un message à classer reste affiché tant qu'il attend, au-delà des derniers. Un message classé suit l'issue qu'on lui a donnée : rattaché ou devenu un dossier, il est « Ajouté au fil » ; écarté, « Ignoré ». Le conseil cherche un expéditeur par son nom, jamais par son adresse, qu'il ne voit pas.
- **Pourquoi** : « retient uniquement ou cela est réellement pertinent » ; un message à classer était sorti des vingt affichés.
- **Écarté** : un filtre par catégorie dans la FAQ (n° 58) ; une recherche dans les baux, les contrats, la Communauté, les annonces de hall, les notifications et les documents de la résidence, dont les listes sont courtes.
- **Tenu par** : `api/tests/test_courriels_affaires_route.py`, `api/tests/test_historique_courriels.py`, `front/e2e/recherches-trois-ecrans.spec.ts`.

### n° 142 · en vigueur — Matériel & clés : le rangement dit son périmètre, à côté du lieu exact
31/12/2026 · #4435 · l'utilisateur, sur capture ; règles dérivées (facultatif, la carte, la fiche suivante) · non écrit dans `SKILL.md`
- **Décidé** : dans la section « Rangement », « Périmètre » et « Lieu exact » tiennent sur la même ligne, l'un sous l'autre au téléphone. Il vaut pour les trois types.
- **Règles dérivées** : il est facultatif, un nom et un lieu exact suffisent toujours (n° 134). La carte l'écrit devant le lieu exact, après 📍 ; le badge 🔹 reste à ce que la clé ouvre. La recherche le lit, et la fiche suivante le reprend. Il ne sort ni sur l'étiquette, ni dans une cloche.
- **Pourquoi** : « Local eau » ne dit pas dans quel bâtiment.
- **Tenu par** : `front/e2e/materiel-perimetre-rangement.spec.ts`, `api/tests/test_materiel.py`.

### n° 143 · en vigueur — Cinq écrans longs en bandeaux pliés
31/12/2026 · #4438 · l'utilisateur, page par page, sur une liste de huit ; règles dérivées (ce qui se lit plié, les liens, le clavier) · non écrit dans `SKILL.md`
- **Décidé** : Annuaire CS & Syndic (les deux consignes de la fiche arrivant), Admin › Audit lots (un bandeau par compte, les deux relevés), Résidence › Fiche (règles, plans, règlement, comptes-rendus d'AG, diagnostics), Résidence › Carnet d'entretien (un bandeau par équipement) et Admin › Lots (constats, clés de charges, plan) arrivent pliés, un seul ouvert à la fois (n° 17). Restent ouverts : l'identité de la résidence, le conseil et le syndic, les recherches, les filtres, l'alerte des visites en retard, le tableau des lots.
- **Règles dérivées** : ce qui demande d'agir se lit SANS déplier — constats, version anglaise à relire, visites attendues, rattachements manquants, « Chargement impossible » (jamais « 0 » sur une lecture ratée). Un lien qui est le SEUL chemin d'un rôle vers un écran ne se plie pas : celui de l'administrateur vers les baux (#4032) reste sous son bandeau. Un lien `#doc-…` ou `#diag-…` ouvre la rubrique qui porte l'élément. Un équipement ou un compte seul s'ouvre sans clic. Une saisie en cours survit au repli (`garder`), et un éditeur replié n'écoute plus le clavier. `SectionRepliee` porte le niveau de titre (`niveau`).
- **Pourquoi** : des écrans à faire défiler longuement avant d'atteindre la section cherchée.
- **Écarté** : Admin › Services, Maintenance IA et Modèles e-mail, proposés en second rang et non retenus.
- **Tenu par** : `front/e2e/pliages-ecrans.spec.ts`, `front/e2e/admin-lots.spec.ts`, `front/e2e/plan-editeur.spec.ts`, `front/e2e/gestion-locative-ses-lots.spec.ts`, `npm run lint:accordeon`.

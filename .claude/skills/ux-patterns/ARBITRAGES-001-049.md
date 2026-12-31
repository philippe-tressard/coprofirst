# Registre des arbitrages d'interface — tranche n° 1 à 49

Les entrées n° 1 à 49 du registre, à leur forme d'origine. Le registre, son format, ses
statuts et les autres entrées : [`ARBITRAGES.md`](ARBITRAGES.md). Scindé le
18/12/2026 à son plafond de 700 lignes, par tranche de numéros (#2910) ; une tranche
pleine ne reçoit plus d'entrée, une révision s'y écrit à sa place.

---

### n° 1 · en vigueur — Le geste de dépliage est asymétrique
18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §3 « Le geste de dépliage »
- **Décidé** : carte repliée, clic n'importe où ; carte dépliée, **seul le titre** replie.
- **Pourquoi** : « cliquable sur toute la zone pour déplier » puis « clic sur le titre seul pour le repliement — pour permettre de sélectionner le texte ».
- **Écarté** : « le titre et lui seul », puis « toute la carte » — trois allers-retours ; l'objection « la carte entière intercepte la sélection » était juste mais hors sujet (le corps déplié arrête déjà la propagation).
- **Tenu par** : `CarteListe` (`onDeplier`), `npm run lint:carte-liste`.

### n° 2 · en vigueur — Le survol colore le TITRE, jamais le fond
17-18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §3
- **Décidé** : au survol d'une carte repliée, le titre passe en couleur primaire, sans soulignement ; le fond ne change pas.
- **Pourquoi** : le fil d'activité fait référence pour le survol comme pour le geste.
- **Écarté** : le fond qui change au survol.
- **Tenu par** : `normes.css` (`.carte-liste:not(.expanded):has(.ec-titre-btn):hover .ec-titre`), sous `@media (hover: hover)`. ⚠️ Le §3 « Le geste de dépliage » écrit encore « le fond change au survol » : périmé (vérifié dans le code le 18/10/2026).

### n° 3 · en vigueur — Le liseré gauche bleu est la référence
17-18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §3
- **Décidé** : le liseré gauche de `.carte-liste` qui passe au bleu ; sauf au fil, où il porte la couleur du type.
- **Pourquoi** : non écrit.
- **Tenu par** : `.carte-liste` (une seule définition, `normes.css`).

### n° 4 · révisé — L'en-tête de carte : le titre a sa ligne
18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §3 « La structure d'en-tête »
- **Décidé** : titre en gras avec actions et chevron sur la 1ʳᵉ ligne · aperçu sur trois lignes · pastilles en dernière ligne. La date est dans la gouttière (n° 19).
- **Pourquoi** : sur téléphone, le titre partageait sa ligne avec les tags et se réduisait à trois points.
- **Écarté** : titre, tags, date et icônes sur une seule ligne.
- **Tenu par** : `EnteteCarte`, `npm run lint:entete-carte`, `e2e/ligne-pastilles.spec.ts`.
- **Historique** : 18/09 — ordre dicté à l'écran (actions sur la ligne du titre, pastilles en dernier) ; 27/09 — au téléphone la dernière ligne passe à la ligne (l'auteur s'y lisait tronqué) ; 10/10 — « date à droite » cède à la gouttière (n° 19) ; 22/12 — au bureau aussi la dernière ligne passe à la ligne, et le 🔹 trop long coupe son texte (derrière un périmètre de cinq lieux, le n° du dossier sortait de la carte, page Dossiers et fil, pliée et dépliée).

### n° 5 · révisé — L'ordre des actions : 🔗 d'abord, toutes dans l'en-tête
18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §3
- **Décidé** : 🔗 copier le lien · 🔄 suite · ✏️ modifier · 📦 archiver, puis le chevron — dans l'en-tête, jamais dans le corps.
- **Pourquoi** : 🔗 est la seule action que tout le monde a : ailleurs, elle sauterait d'un cran selon les droits (05/09). Un crayon caché dans le corps déplié rendait la suppression plus accessible que la correction (10/09).
- **Écarté** : un ordre inversé sur les actualités ; une action dans le corps.
- **Tenu par** : `IconeAction`, `CarteModifiable`, `npm run lint:actions-au-trait`.
- **Historique** : 05/09 — 🔗 en tête ; 24/09 et 02/10 — 📦 remplace 🗑️ sur la vue principale (n° 9) ; 10/10 — pictogrammes au trait, plus d'émoji (n° 19) ; 28/11 — sur la carte d'AFFAIRE, « Partager » prend la place du 🔗 (n° 89).

### n° 6 · en vigueur — Le mode se lit sur l'icône qui l'a ouvert
18/08/2026 (soir) · non retrouvé · l'utilisateur, à l'écran · §13 bis
- **Décidé** : dans la carte d'un objet, l'icône qui a ouvert le formulaire s'inverse (`aria-pressed`) ; un formulaire encadré de création garde son titre.
- **Pourquoi** : « les titres d'état je ne trouve pas ça beau : je mettrais l'icône concernée en plus gros ou inversée ».
- **Écarté** : un titre d'état au-dessus du formulaire (posé le matin même) ; un simple changement de teinte, indistinct du survol.
- **Tenu par** : `styles/composants.css` (une seule règle) — aucun contrôle dédié.

### n° 7 · en vigueur — La section 1 ne porte QUE le titre
18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §0
- **Décidé** : ce qui qualifie l'objet (catégorie, « Saisi pour ») est en section 2.
- **Pourquoi** : sur les tickets, la catégorie était rendue avant le titre.
- **Tenu par** : `npm run lint:etats`, `lint:section-nommee`.

### n° 8 · en vigueur — Déclarer un workflow et le tracer sont deux décisions
18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §16
- **Décidé** : une petite annonce a un workflow — En cours · Réservé · Vendu · Donné · Annulé — et aucun fil d'évolutions.
- **Pourquoi** : la question de la section est « où en est l'objet ? », pas « qui agit ? » ; un vendeur qui a réservé ou vendu a un cycle que ses voisins lisent.
- **Écarté** : « l'annonce n'a qu'un acteur, donc pas de workflow » (écrit le matin même) ; importer `RubriqueHistorique` par réflexe.
- **Tenu par** : la déclaration de l'entité (`#lib/entites/`), `lint:etats`.

### n° 9 · révisé — L'archivage se calcule ; le conseil peut aussi ranger d'un geste
18/08/2026 · #1538 (révision) · l'utilisateur · §8, §16
- **Décidé** : 30 jours après un état terminal, mesuré sur `statut_change_le`, calculé par le serveur (`archivee`). Sur une affaire ou une actualité, le conseil peut aussi archiver (📦) ; prestataires et contrats n'ont que ce geste, et ↩️ pour ressortir. La suppression ne s'offre qu'aux Archives.
- **Pourquoi** : `mis_a_jour_le` repousserait l'archivage à chaque faute corrigée ; un archivage recalculé par l'écran a déjà fait diverger liste et Historique (17/07).
- **Écarté** : un bouton d'archivage seul, sans calcul (deux notions pour la même chose) ; un 🗑️ intitulé « Archiver ».
- **Tenu par** : `utils/archivage.REGLES`, `api/tests/test_suppression_aux_archives.py`, `e2e/archives-prestataires`.
- **Historique** : 24/09 — « aucun bouton 📦 » révisé pour affaires et actualités (« c'est une suppression ou pas ? ») ; 02/10 — prestataires et contrats (#1538).

### n° 10 · en vigueur — Deux droits : éditer, commenter
18/08/2026 · non retrouvé · l'utilisateur · §15
- **Décidé** : éditer = auteur · « saisi pour » · admin ; commenter = les mêmes + le conseil syndical.
- **Pourquoi** : « Seul l'auteur peut l'éditer ou le commenter, avec l'admin, mais aussi le CS peut commenter, pas éditer ». Le résident « saisi pour » était le seul à ne pas pouvoir corriger ce qui parle de lui.
- **Tenu par** : `peut_editer` / `peut_commenter`, `test_droits_editer_commenter.py`, `npm run lint:droits`.

### n° 11 · en vigueur — L'écran dit ce que le serveur fait, ni plus ni moins
18/08/2026 · non retrouvé · règle dérivée · §15
- **Décidé** : un geste ne s'affiche que s'il est permis, et tout geste permis s'affiche.
- **Pourquoi** : plus large, un 403 sur un geste proposé ; plus étroit, une capacité introuvable — les deux le même jour dans `RubriqueHistorique`.
- **Tenu par** : `npm run lint:droits` (en partie).

### n° 12 · en vigueur — L'objet Documents a UNE forme
11/09/2026 · commits #911, #912 · l'utilisateur, à l'écran · §0 bis
- **Décidé** : pastilles « TYPE: nom » en rangée, puis le bouton et le champ de libellé sur la même ligne, puis le compteur.
- **Pourquoi** : trois formes selon l'écran (tickets, actualités, contrats) pour le même objet.
- **Écarté** : bouton et champ empilés ; le champ avant le bouton ; un intitulé au-dessus du champ.
- **Tenu par** : `PastilleFichier`, `FichiersUpload`, `npm run lint:fichiers`.

### n° 13 · en vigueur — La dernière ligne d'une carte est UNE
27/09/2026 · #1329, #1373 · l'utilisateur, à l'écran · §3 « La dernière ligne »
- **Décidé** : catégorie · prestataires (l'état jusqu'au 25/12/2026 : il est au pied de la gouttière, n° 114) · 🔹 · qui la lit · ⚡ Urgente · marqueurs · #numéro · ✍️ auteur · ✨ ; le fil la rend à l'identique, sans 📌.
- **Pourquoi** : la carte d'actualité et le fil différaient de l'affaire sur neuf points.
- **Tenu par** : `PastillesAffaire`, `npm run lint:pastilles`, `e2e/ligne-pastilles.spec.ts`, `test_flux_pastilles.py`.

### n° 14 · en vigueur — L'urgence se dit ⚡, orange, partout
27/09/2026 · #1329 (v2.65.9) · l'utilisateur, à l'écran · §3 Règles
- **Décidé** : un seul glyphe, `GLYPHE_URGENCE` ; 🚨 est banni, manuel compris.
- **Pourquoi** : case, bouton, bandeau et manuel disaient 🚨, la carte ⚡.
- **Écarté** : 🚨.
- **Tenu par** : `npm run lint:pictogrammes`, `lint:options-en-double`.

### n° 15 · en vigueur — Un seul sélecteur de fichiers, 44 px au doigt
27/09/2026 · #1329 · l'utilisateur · §0 bis
- **Décidé** : `FichiersUpload` partout ; les gestes réellement différents se déclarent dans `SELECTEURS_NATIFS`.
- **Pourquoi** : un `<input type="file">` nu restait (`FormulaireDocument`) ; le bouton 📎 faisait 22 px.
- **Tenu par** : `npm run lint:fichiers`, `e2e/depot-fichier.spec.ts`.

### n° 16 · en vigueur — Le manuel montre la VRAIE pastille
27/09/2026 · #1329 (v2.66.2) · l'utilisateur · skill `user-manual`
- **Décidé** : la pastille du manuel est celle du site, phrase au survol recalculée.
- **Pourquoi** : non écrit ici — voir la skill `user-manual`.
- **Écarté** : une couleur propre au manuel.
- **Tenu par** : voir la skill `user-manual`.

### n° 17 · en vigueur — Un seul bloc déplié à la fois, partout
30/09/2026 · v2.87.0 (PR #1487) · l'utilisateur, demande · §3 Règles, `#lib/accordeon`
- **Décidé** : cartes, années d'archives, colonnes vides du kanban, sections de formulaire, réponses, `<details>` — « sans exception, formulaires compris ». Deux exceptions : une section **modifiée** reste ouverte, une carte **en correction** aussi. Une seule mécanique (`basculer`, `membre`, `listeMembre`, l'écouteur des `<details>` posé par le layout) ; le bloc ouvert remonte à l'écran quand le repli d'un voisin l'en a fait sortir (`amenerEnVue`).
- **Pourquoi** : signalé dans Admin › IA : « on se trouve à la fin de la section ouverte ».
- **Écarté** : un `Set` d'ouverture (« ce n'est pas un accordéon », colonnes vides du kanban).
- **Tenu par** : `npm run lint:accordeon`, `e2e/accordeon`.

### n° 18 · en vigueur — Le compteur d'une rangée de filtres : sur la pastille RETENUE seule
10/10/2026 · v2.130.0 (#1794), v2.131.0 · l'utilisateur, sur maquette · §5
- **Décidé** : la pastille retenue — « Tous » compris — porte le nombre affiché (filtres et recherche appliqués), en vignette `Compte` inversée ; les autres n'en portent pas.
- **Pourquoi** : « compteur uniquement pour la pastille retenue », à appliquer à toute nouvelle demande.
- **Écarté** : un nombre dans chaque pastille (maquette B, livrée en v2.130.0), puis quatre autres variantes — maquette J retenue parmi dix.
- **Tenu par** : `npm run lint:compte-filtres`, `e2e/compte-filtres-affaires`, `e2e/pastille-me-concerne` (le fil).
- **Historique** : 31/12/2026, l'utilisateur : au fil d'activité, les Archives n'entrent dans le nombre que dépliées.

### n° 19 · en vigueur — La page Affaires est le standard des listes du site
10/10/2026 · #1819 · l'utilisateur, sur maquette puis demande · §3 « La carte d'AFFAIRE »
- **Décidé** : gouttière à gauche (la date — en taille de texte depuis le n° 114 —, puis ce qui classe), densité aérée, actions au trait (`IconeAction`), dernière ligne en capsules dont seuls l'état, « qui la lit » et l'urgence sont teintés. Briques `CarteListe`, `Gouttiere`, `ReglagesListe`. Un tableau reste un tableau (actions au trait et capsules, pas de gouttière).
- **Pourquoi** : « plus premium et aérée, sans perdre aucune information » ; puis, le soir même : « elle doit devenir un standard pour les autres pages similaires ».
- **Écarté** : quatre autres maquettes (B « Gouttière » retenue parmi cinq) ; la règle R5 « une page à la fois » a cédé à la demande explicite.
- **Tenu par** : `npm run lint:carte-liste`, `lint:actions-au-trait`, `e2e/gouttiere-nature`.
- **Historique** : maquette https://claude.ai/artifact/TUunrVHAwxQGhHgUn9wrGW. Remplace n° 44 (F1) et la « date à droite » du n° 4.

### n° 20 · en vigueur — Une affaire DÉPLIÉE se lit en trois étapes
16/10/2026 · v2.169.0 (PR #2031) · l'utilisateur, sur maquette · §3
- **Décidé** : `RubriqueEtape` — un jalon sur un rail à gauche, un encart teinté (neutre · bleu · vert), pliable. « La demande » · « La suite · n entrées » (trois, puis « plus anciennes ») · « La synthèse » en dernier (texte, puis chiffres). Une seule dépliée à la fois, la demande d'abord ; pliée, une étape dit l'essentiel sur une ligne (`resume`). La Suite de synthèse quitte le fil (`entreesDuFil`) ; repliée, la carte porte « 🧾 Synthèse ». Une suite se supprime après confirmation.
- **Pourquoi** : la maquette A du 15/10 avait des intitulés de deux styles et des limites floues ; sans résumé, le pliage cacherait la conclusion.
- **Écarté** : la maquette A sur la carte ; huit autres maquettes (G retenue parmi dix, en deux tours).
- **Tenu par** : `e2e/carte-affaire-close`, `e2e/fil-rubriques-affaire` (parité avec le fil).
- **Historique** : 18/10 — étendu au fil, qui s'ouvre sur « La suite » (n° 66). 20/10 — livré au fil (v3.4.0, #2078) : le fil rend `CorpsCarteTicket`, `ouverteParDefaut="suite"` ; `e2e/fil-rubriques-affaire` tient la parité.

### n° 21 · en vigueur — Lancer l'assistant IA : ✨, puis ⏳ qui clignote
17/10/2026 · sans ticket — v2.176.0 (PR #2063) · l'utilisateur, demande · §3, briques
- **Décidé** : `IconeIA {enCours}` — `sparkles` au repos, `hourglass` Bleu Seine qui clignote pendant l'appel (immobile sous `prefers-reduced-motion`) ; le bouton porte `aria-busy` et se désactive, à **pleine opacité**. ✨ ne se dit que de l'IA. La marque « rédigé avec l'assistant » (`MarqueIA`) n'est pas un geste et ne clignote pas.
- **Pourquoi** : « standardise partout le principe […] est-il possible de le faire clignoter ? » ; à demi-teinte, l'attente se lisait comme un refus.
- **Écarté** : ✨ sur la « Présélection recommandée » des accès d'un bail (une règle, pas l'assistant).
- **Tenu par** : `npm run lint:geste-ia`, `e2e/assistant-ia`.

### n° 22 · ouvert — Unifier Libellé → Titre, Notes / Contenu → Description ?
16/08/2026 · non retrouvé · question posée, non tranchée · §9 quinquies
- **Décidé** : rien. Décision fonctionnelle (libellés lus par les résidents), pas un renommage de classe.

### n° 23 · en vigueur — Le cadre : une entité, quatre rendus
17/08/2026 · #430 (lots #431, #433, #432) · l'utilisateur · §0
- **Décidé** : Affichage · Création · Édition · Évolution ; sections dans l'ordre de `SECTIONS_ORDRE` ; toute divergence entre rendus se déclare avec son motif (R4) ; un enrichissement se propose sur UN écran, se constate, puis se généralise (R5).
- **Pourquoi** : relevé de 42 couples menu/entité — l'artefact lié en tête du §0 (`CADRE.md`).
- **Écarté** : « Commentaire » comme nom du quatrième état (trop étroit).
- **Tenu par** : `npm run lint:etats`, `lint:ordre-sections`.

### n° 24 · en vigueur — Le bouton de soumission dit « Enregistrer », partout
17/08/2026 · #396 · l'utilisateur · §9 quinquies bis
- **Décidé** : « Enregistrer » au repos, « Enregistrement… » pendant l'envoi, sur tous les formulaires de création. Hors champ : authentification, imports, mot de passe.
- **Pourquoi** : sept formulaires portaient six libellés.
- **Écarté** : « Publier » / « Enregistrer brouillon » selon la case (la Diffusion le dit déjà).
- **Tenu par** : `npm run lint:soumission`.

### n° 25 · en vigueur — L'en-tête de page a UNE marge, 1,5 rem
17/08/2026 · #372 · l'utilisateur · §13
- **Décidé** : la prop `marge` d'`EntetePage` est retirée ; aucune exception.
- **Pourquoi** : six écrans divergeaient, le titre sautait d'une page à l'autre ; « la valeur du plus grand nombre gagne ».
- **Écarté** : centraliser les six valeurs dans une prop (lisibles, mais pérennes).
- **Tenu par** : `npm run lint:entetes`.

### n° 26 · révisé — Une actualité n'a pas de workflow… mais un suivi optionnel
18/08/2026 · non retrouvé · l'utilisateur · §16
- **Décidé** : pas de workflow d'affaire sur une actualité ; son Publié / Brouillon est une décision de diffusion. Depuis le 10/10, un **suivi optionnel** à trois états — Ouvert · Résolu · Annulé (`ETATS_SUIVI_ACTUALITE`).
- **Pourquoi** : « En cours », « Résolu » faisaient ressembler une annonce à un dossier suivi (ré-arbitré le 18/08, après l'avoir ouvert la veille).
- **Écarté** : le workflow complet d'une affaire.
- **Tenu par** : la déclaration (`sansObjet`), `#lib/suivi-actualite`.
- **Historique** : 10/10 — suivi optionnel, v2.131.0 (#1807). ⚠️ Le §16 dit encore « c'est définitif » : périmé (vérifié dans le code le 18/10/2026).

### n° 27 · en vigueur — La Diffusion se rouvre à l'édition
18/08/2026 · non retrouvé · l'utilisateur · §0
- **Décidé** : la section Diffusion est présente en édition ; **seule la transition décoché → coché envoie**.
- **Pourquoi** : « le CS doit pouvoir décider d'envoyer au syndic un objet déjà saisi ».
- **Écarté** : rouvrir la case sans que le serveur la consomme (elle promettrait un envoi qui n'a pas lieu).
- **Tenu par** : le serveur (transition seule) — aucun contrôle nommé dans la skill.

### n° 28 · en vigueur — Le kanban du calendrier EST un workflow
18/08/2026 · non retrouvé · non dit · §9 sexies
- **Décidé** : la section s'appelle Workflow ; un changement de colonne est une transition tracée.
- **Pourquoi** : ses colonnes répondent à « où en est cet objet ? ».
- **Écarté** : un second champ d'état « Suivi Kanban » ; ranger le kanban dans la Diffusion.
- **Tenu par** : `KANBAN_COLS` (`#lib/kanban`), contrôle du kanban (job `test-scripts`).

### n° 29 · en vigueur — Une seule largeur de saisie
18/08/2026 · non retrouvé · l'utilisateur · §9
- **Décidé** : `--largeur-saisie` (100 % du conteneur), posée par le squelette, sur tous les formulaires ; jamais une largeur écrite dans une page. Les modales gardent la leur.
- **Pourquoi** : le cap à 720 px arrêtait la boîte de création avant les cartes de la liste.
- **Écarté** : 640 / 720 px selon l'écran ; la liste `ROUTES_LARGEUR_PLEINE` (retirée).
- **Tenu par** : `npm run lint:largeur-saisie` — aucune largeur de saisie écrite dans un écran (#2976).

### n° 30 · en vigueur — Le fil d'évolutions montre les photos en grand
18/08/2026 · non retrouvé · l'utilisateur, à l'écran · §11
- **Décidé** : `PiecesJointes format='grand'` là où l'on a demandé à voir (fil déplié, Historique) ; `'vignette'` là où l'on survole.
- **Pourquoi** : sur un suivi de calendrier, les photos sont tout le contenu, réduites à des timbres-poste.
- **Écarté** : la vignette dans le fil d'évolutions.
- **Tenu par** : aucun garde-fou nommé.

### n° 31 · en vigueur — L'annulation vit à côté d'« Enregistrer »
18/08/2026 · #367 (révision) · non dit · §13
- **Décidé** : le bouton d'ouverture (`BoutonNouveau`) s'efface pendant la saisie ; l'annulation est au pied du formulaire, jamais en double dans l'en-tête. Jamais de modale pour créer.
- **Pourquoi** : trois paradigmes de création, un bouton excentré, deux commandes d'annulation (signalé trois fois).
- **Écarté** : la bascule « + … » ⇆ « ✕ Annuler » dans l'en-tête (#367, 15/08).
- **Tenu par** : `BoutonNouveau`, `npm run lint:formulaires`.
- **Historique** : ⚠️ le §14 « Les trois règles » (règle 1) et son exemple disent encore « ✕ Annuler » dans l'en-tête : périmé (vérifié dans `BoutonNouveau.svelte` le 18/10/2026).

### n° 32 · en vigueur — L'administration est UNE page
19/08/2026 · non retrouvé · l'utilisateur, à l'écran · §9
- **Décidé** : un écran d'administration est un onglet (`Onglet*.svelte`), jamais une route ; ce qui attend un geste de l'admin est l'onglet « À traiter » (n° 62).
- **Pourquoi** : « fiche copropriété et Périmètre sont des pages autonomes alors que les autres sont intégrées au menu Paramétrage : uniformise cela ».
- **Écarté** : un bouton « ← Retour » posé la veille.
- **Tenu par** : `npm run lint:routes`.

### n° 33 · en vigueur — L'anatomie d'un écran d'administration
19/08/2026 · non retrouvé · l'utilisateur, à l'écran · §9
- **Décidé** : `EntetePage` + retour, `config-section`, `SectionFormulaire`, `.form-actions`, `.modal-footer` ; champ beige sur carte blanche ; pas d'émoji dans un titre de section.
- **Pourquoi** : « l'écran WhatsApp n'est pas très beau, fais ressortir les sections, on s'y perd visuellement ».
- **Tenu par** : `npm run lint:champs`.

### n° 34 · révisé — Le seuil des listes courtes : 6
29/08/2026 · #491 · l'utilisateur · §0 « Le seuil des listes courtes »
- **Décidé** : une liste de 6 entrées ou moins qui fait choisir se rend en pastilles — filtres ET champs de formulaire ; au-delà, une liste à l'allure de pastille (`PastilleDeroulante`). Le tri est la seule exception déclarée.
- **Pourquoi** : sept pastilles réécrites à la main ; le seuil est écrit pour que la question ne se repose pas à chaque écran.
- **Écarté** : un `<select>` natif dans une barre de filtres ; convertir un vrai `radiogroup` (perte d'accessibilité).
- **Tenu par** : aucun garde-fou nommé — le contrôle « seuil-listes » retiré le 28/12/2026 (n’a jamais rien refusé) ; la relecture le porte.
- **Historique** : 06/09 — l'utilisateur dit « ≤ 5 », même verdict sur tout le produit ; 24/09 — `PastilleDeroulante` au-delà du seuil ; 26/09 — champs de formulaire compris (#1329).

### n° 35 · en vigueur — L'onglet actif se voit : trois marques
30/08/2026 · non retrouvé · l'utilisateur, à l'écran · §4 bis
- **Décidé** : liseré bas, couleur primaire, graisse 600 — les trois ; un écran ne redéfinit jamais `.tabs button` en entier.
- **Pourquoi** : « on ne voit pas l'onglet actif ; ajoute ce design dans l'UX et applique-le à tous ».
- **Écarté** : une marque seule.
- **Tenu par** : `styles/ecrans.css` — aucun contrôle dédié.

### n° 36 · remplacé par n° 39 — La modale, format standard d'édition
30/08/2026 · non retrouvé · l'utilisateur, à l'écran · §14 bis
- **Décidé** : (historique) l'édition d'un objet s'ouvre en modale.
- **Pourquoi** : « une édition interrompt une lecture ; déplier un formulaire au milieu d'une liste déplace tout ce qui est en dessous ».
- **Historique** : 06/09 — tranché autrement (n° 39) ; le raisonnement n'a pas été réfuté.

### n° 37 · en vigueur — Le cadre se pose là où le geste est connu
30/08/2026 · non retrouvé · règle dérivée · §14
- **Décidé** : le composant de formulaire pose son cadre s'il reçoit le geste (`modeEdition`) ; sinon l'écran appelant. Le choix vit dans `CadreFormulaire`.
- **Pourquoi** : poser le cadre dans la page oblige à deux branches qui montent le même formulaire.
- **Tenu par** : `npm run lint:formulaires`.

### n° 38 · en vigueur — Un onglet est une adresse
05/09/2026 · non retrouvé · l'utilisateur, demande · §4
- **Décidé** : chaque onglet et sous-onglet a son URL (`BarreOnglets`, `#lib/pages.ts`, `reroute`) ; plate pour un contenu, imbriquée pour une vue. Admin reste sur `?onglet=`.
- **Pourquoi** : envoyer une petite annonce ne donnait à copier que l'adresse de la page voisine ; « sauf admin », demandé.
- **Écarté** : un segment de reste `[...vue]` (il déplace les écrans) ; se replier sur le premier onglet pour une adresse inconnue.
- **Tenu par** : `test_liens_front.py`, `npm run lint:onglets-reserves`.

### n° 39 · en vigueur — Créer et corriger emploient la même boîte dans la page
06/09/2026 · non retrouvé · l'utilisateur, à l'écran · §14 bis
- **Décidé** : un seul format pour les deux gestes ; les modales restent pour confirmer, accompagner un geste, téléverser, la visionneuse.
- **Pourquoi** : « la boîte d'édition n'est pas standard à l'UX, elle apparaît dans une fenêtre indépendante […] pas de spécifique ».
- **Écarté** : la modale d'édition (n° 36).
- **Tenu par** : `npm run lint:formulaires`, `lint:geste-edition` (règle E).

### n° 40 · en vigueur — La correction s'ouvre à la place du corps de la carte
10/09/2026 · #889 · l'utilisateur, à l'écran · §14 ter
- **Décidé** : l'en-tête reste (titre, tags, actions), seul le corps cède la place au formulaire (`encadre={false}`) ; sans `cle`, rien ne défile. Composant : `CarteModifiable`.
- **Pourquoi** : « l'affaire modifiée passe en premier ! prends exemple sur tickets ».
- **Écarté** : en bas de page, en haut de page, la carte entière remplacée — trois positions en une journée.
- **Tenu par** : `npm run lint:geste-edition` (règles B à E).

### n° 41 · en vigueur — Ce qui qualifie la liste reste au-dessus du formulaire
12/09/2026 · non retrouvé · l'utilisateur, à l'écran · §0 ter
- **Décidé** : sous le titre de page : avertissement ou bandeau · filtres · formulaire ouvert · liste.
- **Pourquoi** : l'avertissement sur les tickets d'urgence disparaissait au moment précis où l'on en crée un.
- **Tenu par** : aucun garde-fou nommé — le contrôle « filtre-avant-formulaire » retiré le 28/12/2026 (n’a jamais rien refusé) ; la relecture le porte.

### n° 42 · en vigueur — Le nom affiché est celui du propriétaire
12/09/2026 · #1104 (21/09) · l'utilisateur · §15
- **Décidé** : un objet « Saisi pour » affiche `nomProprietaire` ; la case de copie dit `nomCopie` — deux questions. (Le nom affiché a cessé d'être composé au front : servi en `nom_proprietaire` depuis #2508.)
- **Pourquoi** : un écran affichait le rédacteur (`auteur_nom`) à trois lignes de la bonne fonction.
- **Écarté** : `objet.auteur_nom` dans un écran.
- **Tenu par** : `npm run lint:nom-proprietaire`, `test_proprietaire_expose.py`.

### n° 43 · en vigueur — La saisie qui accompagne un geste reste une fenêtre
14/09/2026 · #931 · non dit · §14
- **Décidé** : un motif (signaler au conseil) passe par `Saisie.svelte`, la version ouverte de `Confirmation`.
- **Pourquoi** : le motif ne crée ni ne corrige aucun objet ; la règle la plus déployée (seize confirmations) l'emporte.
- **Écarté** : ouvrir le motif dans la rangée (un état d'ouverture par ligne, retiré à seize appels).
- **Tenu par** : en partie — `npm run lint:formulaires` refuse un champ dans une fenêtre et y déclare `Saisie.svelte` (#931) ; `npm run lint:confirmation` refuse `prompt()`. Qu'un motif passe par `Saisie` plutôt que par la rangée, aucun contrôle ne le lit (#2976).

### n° 44 · remplacé par n° 19 — La densité « F1 »
18/09/2026 · non retrouvé · l'utilisateur, à l'écran · §3 « La densité »
- **Décidé** : (historique) carte de ticket de 206 à 110 px ; actions à 22 px au bureau.
- **Pourquoi** : six essais ; les 13 px de blanc venaient des boutons, pas des marges.
- **Écarté** : les actions sorties du flux (`position: absolute`).
- **Historique** : 10/10 — relâchée par la forme aérée (n° 19). Le principe reste : chaque bloc décide de son espacement.

### n° 45 · révisé — Le kanban condensé
18/09/2026 · #1161 · l'utilisateur, à l'écran · §12 bis
- **Décidé** : la brique est `ItemKanban` (celle de `/tickets/kanban`) ; une colonne vide se réduit à son titre vertical, « Aucune affaire » lisible dans le pli ; l'accueil borne ses colonnes à `MAX_CARTES_ACCUEIL`.
- **Pourquoi** : 30 px au lieu de 200 pour une étape vide, rendus aux colonnes pleines.
- **Écarté** : la variante K4 (icône en dernière ligne) ; une colonne vide qui disparaît.
- **Tenu par** : `npm run lint:plafond-liste`.
- **Historique** : 19/09 — « utilise le même UX des briques » ; 20/09 — le mot dans le pli ; 30/09 — une seule colonne vide dépliée (n° 17).

### n° 46 · remplacé par n° 84 — Le pliage : obligatoire → déplié, facultatif → plié
20/09/2026 · #1095 · l'utilisateur · §0 « Le pliage »
- **Décidé** : la règle se calcule ; un écart exige `exceptionPliage`. Exceptions arbitrées : Au nom de (obligatoire mais pliée), Pièces jointes (facultative mais dépliée). Une valeur autre que le défaut rouvre la section.
- **Pourquoi** : le défaut d'« Au nom de » est juste presque toujours ; les pièces jointes sont le premier geste au téléphone.
- **Écarté** : Destinataires en troisième exception (non `requis`, elle suit la règle).
- **Tenu par** : `npm run lint:etats` (dans les deux sens), `lint:pliage-transmis`.

### n° 47 · en vigueur — Photos et documents : une seule section
20/09/2026 · #1095 · l'utilisateur · §0
- **Décidé** : « Pièces jointes », avec un nom affiché pour une photo comme pour un PDF ; les deux réservoirs restent distincts dans le modèle.
- **Pourquoi** : non écrit.
- **Écarté** : deux sections (écrit « jamais fusionnées » depuis le 17/08).
- **Tenu par** : `SECTIONS_ORDRE`, `lint:etats`.

### n° 48 · en vigueur — Le cadre recomposé ; la section s'appelle « Périmètre »
21/09/2026 · #1095 · l'utilisateur · §0
- **Décidé** : « Champs spécifiques » scindée (Nature, Au nom de, Mise en avant) ; Équipement, Intervenant, Suivi entrent ; Périmètre remonte avant la Description.
- **Pourquoi** : une section à trois intitulés rendait une divergence indéclarable ; « il a fallu plusieurs semaines pour l'UX de Périmètre, ne le casse pas » ; « Qui le voit est une CONSÉQUENCE, la section est Périmètre ».
- **Écarté** : l'intitulé « Qui le voit » (un lot).
- **Tenu par** : `SECTIONS_ORDRE`, `npm run lint:ordre-sections`.

### n° 49 · remplacé par n° 91 — Un libellé nomme l'objet, et le mot vient de sa déclaration
21/09/2026 · #1107 · non dit · §15
- **Décidé** : « Affaire » et « Actualité » à l'écran (`libelle`, `libelleNouveau`, `libelleModifier`), jamais le nom du modèle.
- **Pourquoi** : le mot de code fuyait jusqu'aux boutons — vingt libellés dans seize fichiers.
- **Tenu par** : `npm run lint:vocabulaire-ecran`, `test_vocabulaire_affaire.py`.

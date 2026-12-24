# Registre des arbitrages d'interface — tranche n° 50 à 79

Les entrées n° 50 à 79 du registre, à leur forme d'origine. Le registre, son format, ses
statuts et les entrées n° 80 et suivantes : [`ARBITRAGES.md`](ARBITRAGES.md). Scindée le
24/12/2026, par tranche de numéros (#2910, #3932) ; une tranche pleine ne reçoit plus
d'entrée, une révision s'y écrit à sa place.

---

### n° 50 · en vigueur — L'étoile dit l'état du champ
22/09/2026 · #1121 · l'utilisateur, à l'écran · §9
- **Décidé** : `EtoileRequis`, collée au libellé, rouge tant que le champ est vide ; une valeur par défaut active (« Tous ») compte comme une valeur.
- **Pourquoi** : « * rouge, c'est uniquement s'il n'y a aucune valeur » (27/09).
- **Écarté** : l'astérisque tapée ; « (optionnel) ».
- **Tenu par** : `npm run lint:champs`, `e2e/etoile-valeur-defaut.spec.ts`.

### n° 51 · en vigueur — Un seul formulaire d'affaire ; les sections sans objet restent à leur rang
23/09/2026 · non retrouvé · l'utilisateur, sur maquette · §0
- **Décidé** : un seul « + Nouvelle affaire » ; une section qui ne s'applique pas à la nature reste à son rang, atténuée, 🔒 et motif écrit (`inactivePour`) ; ce qu'elle portait ne part pas.
- **Pourquoi** : « un seul “+ Nouvelle affaire”… selon la catégorie, les sections peuvent changer — grisées, pliées, inactives ».
- **Écarté** : les hachures du premier jet (style A retenu sur captures) ; un fond bleu sur la pastille d'en-tête (on la croyait cochée).
- **Tenu par** : `motifInactif()`, `lint:etats`.

### n° 52 · en vigueur — Les titres de section se lisent partout pareil
23/09/2026 · non retrouvé · l'utilisateur, à l'écran · §9 septies
- **Décidé** : la section 1 vit dans `SectionTitre` ; dans une section à plusieurs champs, le libellé se lit un cran sous le titre de section.
- **Pourquoi** : « normalise les titres des sections » ; la hiérarchie se lisait à l'envers.
- **Tenu par** : `npm run lint:section-nommee`.

### n° 53 · révisé — L'ordre des sections se lit dans `SECTIONS_ORDRE`
12/09/2026 · #1095, #1096 · l'utilisateur · §0, §9 sexies
- **Décidé** : l'ordre, les libellés et le nombre ne se lisent que dans `front/src/lib/entites/types.ts` ; `ChampsCommuns` rend les sections communes.
- **Pourquoi** : « Options de publication » n'avait aucun rang ; l'épinglage vivait dans la Diffusion du calendrier.
- **Écarté** : un épinglage dans la Diffusion (une dépendance n'est pas un rang) ; recopier la table ou son compte.
- **Tenu par** : `npm run lint:ordre-sections`, `lint:consignes`.
- **Historique** : 12/09 — Options de publication au rang 3 ; 21/09 — recomposé (n° 48) ; 23/09 — Mise en avant après Destinataires (#1096 : « elles sont complémentaires »). ⚠️ La table du §9 sexies est une copie d'avant le 21/09 : périmée (vérifié dans `types.ts` le 18/10/2026).

### n° 54 · en vigueur — Mouvement et retour au toucher
24/09/2026 · non retrouvé · l'utilisateur, demande · §17
- **Décidé** : jetons de durée et de courbe, aucune durée écrite ; un corps déplié entre en 200 ms ; appui `scale(0.97)` ; animation sans fin réservée à une attente ; survol sous `@media (hover: hover)`.
- **Pourquoi** : essayé sur les Petites annonces (v2.44.0), généralisé le même jour à la demande.
- **Écarté** : `transition: all` ; une hauteur animée.
- **Tenu par** : `npm run lint:mouvement`, `lint:animations-infinies`, `lint:survol`.

### n° 55 · en vigueur — Les destinataires : la nomenclature
25/09/2026 · #1301, #1311, #1436 · l'utilisateur · §2 bis
- **Décidé** : libellés au pluriel ; « Tous », jamais « Tous les résidents » ; un résident habite (occupant ou locataire). « Résident concerné » entre Locataires et Conseil syndical ; chaque catégorie d'affaire a son défaut.
- **Pourquoi** : « Tous les résidents était faux, car un copropriétaire bailleur ou un bailleur n'est pas résident ».
- **Écarté** : renommer le code `résidents` (une migration) ; retirer la pastille « Conseil syndical » (26/09, à l'écran : trois degrés de restriction, pas un doublon).
- **Tenu par** : `test_libelle_tous.py`, `test_lecture_pastille.py`, `test_lecture_pastille_servie.py`, `e2e/destinataires-panne.spec.ts`.

### n° 56 · en vigueur — Le NEW rouge, partout
26/09/2026 · non retrouvé · l'utilisateur · §3
- **Décidé** : `BadgeNouveau` dit « NEW », en rouge, fixe.
- **Pourquoi** : non écrit — seule trace : la mention en §3, où une maquette d'affaires ne l'a pas défait (10/10).
- **Écarté** : « Nouveau ».
- **Tenu par** : `npm run lint:badge-nouveau` — « NEW » ou « Nouveau » écrit à la main hors de `BadgeNouveau` (#2976).

### n° 57 · en vigueur — Un message : deux régimes
26/09/2026 · non retrouvé · non dit · §17
- **Décidé** : un message simple va au coin fixe (`Toast`) ; la suite d'un geste naît de l'élément (bulle ancrée). 23/10/2026 (#2168) : une erreur reste jusqu'à ce qu'on la ferme.
- **Pourquoi** : une place prévisible pour l'un, l'origine du geste pour l'autre (`emil-design-eng`) ; partie en 4 s, une erreur n'était lue que par qui regardait (WCAG 2.2.1, audit `apple-design`).
- **Tenu par** : `e2e/toast.spec.ts` (l'erreur reste, le survol retient la réussite).

### n° 58 · en vigueur — Une recherche libre remplace le filtre « Catégorie »
27/09/2026 · #1397 (v2.72.0) · l'utilisateur, sur maquette · §5 bis
- **Décidé** : la règle est au serveur et ne lit que ce que l'écran montre ; la carte dit où le mot a été trouvé ; les Archives sur demande.
- **Pourquoi** : maquette A, avec l'extrait et les Archives de la C — https://claude.ai/artifact/BRYAWNn4EZAx1EBTHHNMQu
- **Écarté** : le filtre par catégorie ; une seconde règle de recherche à l'écran.
- **Tenu par** : `test_recherche_affaires.py`, `recherche_affaires.py --selftest`.

### n° 59 · en vigueur — La charte : tailles de texte et couleurs d'état
27/09/2026 · #1055 · l'utilisateur, sur maquette · §18
- **Décidé** : une taille hors échelle se range au cran supérieur ; un état prend son jeton et ses dérivés ; `--color-warning` ne sert jamais au texte.
- **Pourquoi** : posé par l'utilisateur comme règle de tout le projet — https://claude.ai/artifact/5EUqnbiH4HSF8wJe4khAgP
- **Écarté** : les teintes de Tailwind ; rétrécir un texte.
- **Tenu par** : `npm run lint:charte-valeurs`, `lint:badge`, `lint:encart-avertissement`, `lint:texte-avertissement` (#2167).

### n° 60 · en vigueur — L'auteur d'une idée ou d'un sondage ne s'affiche jamais
27/09/2026 · #1373 · non dit · §3
- **Décidé** : leurs cartes ne nomment pas l'auteur ; la petite annonce nomme le sien.
- **Pourquoi** : leurs API ne l'exposent pas, et l'exposer serait une décision de données personnelles.
- **Tenu par** : `npm run lint:pastilles`.

### n° 61 · en vigueur — La correction d'une Suite rouvre toutes ses sections
01/10/2026 · non retrouvé · l'utilisateur · §0
- **Décidé** : Suivi compris ; elle corrige l'entrée à sa date, jamais une étape de plus ; sans Diffusion.
- **Pourquoi** : « l'édition d'une suite doit permettre de modifier toutes les sections éditables et surtout le suivi ».
- **Tenu par** : `test_correction_suite.py`, `e2e/correction-suite.spec.ts`.

### n° 62 · en vigueur — « À traiter » : un onglet d'admin, sans redirection des anciennes clés
01/10/2026 · non retrouvé · non dit · §9
- **Décidé** : comptes en attente, commandes d'accès, demandes de profil en sections d'un même onglet ; une file de plus s'y ajoute comme section.
- **Pourquoi** : non écrit.
- **Écarté** : rediriger `comptes`, `acces`, `demandes_profil` (les liens de l'API ont été corrigés à la place).
- **Tenu par** : `test_liens_front.py`, `npm run lint:routes`.

### n° 63 · remplacé par n° 66 — L'affaire dépliée AU FIL : maquette A
15/10/2026 · non retrouvé · l'utilisateur, sur maquette · §3 « L'affaire DÉPLIÉE au fil »
- **Décidé** : au fil, « Dernière mise à jour » · « Synthèse » · « Demande initiale » pliée (`FluxRubriquesAffaire`) ; chaque rubrique porte ses pièces.
- **Pourquoi** : sur TK-109008, les photos de la clôture s'affichaient sous le texte de la demande, sans dire d'où elles venaient.
- **Écarté** : quatre autres maquettes.
- **Tenu par** : `test_flux_affaire_rubriques.py`, `e2e/fil-rubriques-affaire.spec.ts`.
- **Historique** : ⚠️ le n° 20 (16/10) dit remplacer la maquette A ; le code (18/10/2026) rend G sur la carte (`CorpsCarteTicket`) et **A au fil** (`FluxCorps`). Une même affaire dépliée avait donc deux rendus. 18/10 — arbitré : n° 66.

### n° 64 · en vigueur — La synthèse enrichit la carte, elle ne la date pas
15/10/2026 · non retrouvé · non dit · §3
- **Décidé** : la Suite `synthese` n'est pas une candidate du fil.
- **Pourquoi** : validée un ou deux jours après la clôture, l'affaire remonterait en tête et se lirait comme une nouvelle panne.
- **Tenu par** : `test_flux_affaire_rubriques.py`.

### n° 65 · en vigueur — Le lien d'une affaire rend SA CARTE, dépliée
15/10/2026 · non retrouvé · l'utilisateur, à l'écran · §13
- **Décidé** : `/tickets/[id]` rend `ListeTickets` sur une liste d'une affaire, dépliée, avec les gestes de la liste ; reste propre : le fil de messages.
- **Pourquoi** : « affichée d'une manière différente du fil d'actualité ou de la page ».
- **Écarté** : une fiche de détail à part (en-tête, boutons d'état, Historique).
- **Tenu par** : `e2e/lien-affaire-depliee.spec.ts`.

### n° 66 · en vigueur — L'affaire dépliée a UN rendu ; le fil s'ouvre sur « La suite »
18/10/2026 · v3.4.0 (#2078) · l'utilisateur, sur recommandation · §3
- **Décidé** : la brique des trois étapes (`RubriqueEtape`, n° 20) rend l'affaire dépliée partout, fil d'activité compris ; seule l'étape dépliée par défaut dépend du contexte — « La demande » dans la liste, **« La suite »** au fil.
- **Pourquoi** : un objet, un rendu (n° 65) ; et le fil montre d'abord ce qui vient d'arriver, ce que la maquette A (n° 63) faisait bien.
- **Écarté** : le fil en G à l'identique, ouvert sur la demande (l'actualité passerait derrière elle) ; garder A au fil en déclarant la divergence (deux composants, deux allures).
- **Tenu par** : `e2e/fil-rubriques-affaire.spec.ts` — la même affaire lue au fil et dans la liste a les mêmes étapes (titres, ordre, teintes, résumés) ; seule l'ouverture par défaut diffère.
- **Historique** : 18/10 — arbitré, maquette validée à l'écran. 20/10 — livré (v3.4.0, #2078) : `FluxAffaireEtapes` charge l'affaire et son fil à l'ouverture, `FluxRubriquesAffaire` est retiré, aucun changement d'API. L'affichage reste à constater en production.

### n° 67 · en vigueur — Après « Enregistrer » un CR, l'affaire suivante s'ouvre, son titre en haut
20/10/2026 · #2082 · l'utilisateur · §3
- **Décidé** : au point CS / Syndic, enregistrer le compte rendu d'une affaire déplie la ligne suivante du tableau et place son titre en haut de l'écran, mesuré après le repli de la précédente (`amenerEnHaut`).
- **Pourquoi** : « c'est très perturbant de perdre le fil des affaires […] fait perdre du temps à rechercher l'affaire suivante ».
- **Écarté** : rester sur place, rien d'ouvert (proposé, refusé).
- **Tenu par** : `e2e/point-conseil.spec.ts`.

### n° 68 · remplacé par n° 71 — Vignette Public / Privé : Privé = lue du CS et du syndic seuls
20/10/2026 · #2082 · l'utilisateur · §3
- **Décidé** : chaque affaire du reporting (tableau, PDF, relecture) porte « Public » ou « Privé » ; Privé quand aucun compte hors du conseil et du syndic ne la lit, auteur résident compris — calculé au serveur par `ticket_visible` (`lecteurs_du_conseil`).
- **Pourquoi** : « Privé = CS & Syndic / Public = tout autre cas ».
- **Écarté** : Privé quand seul l'auteur résident la lit en plus du conseil.
- **Tenu par** : `test_points_conseil_etats.py`.

### n° 69 · en vigueur — L'état décidé au point ne s'applique qu'à la validation ; « À l'AG » reste à l'AG
20/10/2026 · #2082 · l'utilisateur · §3
- **Décidé** : la saisie d'un CR montre l'état actuel et l'« état à la validation » — « Chez le syndic » d'office pour une affaire ouverte, son état sinon ; posé par une Suite d'état à la validation seulement ; une affaire close ailleurs n'est pas rouverte.
- **Pourquoi** : « offrir la possibilité de changer l'état à la validation du CR (pas avant) » ; « si une affaire a son suivi à AG, ne pas par défaut la mettre à Chez le syndic ».
- **Tenu par** : `test_points_conseil_etats.py`.

### n° 70 · en vigueur — Affaires liées : rassemblées, la plus ancienne absorbe et reste ouverte
20/10/2026 · #2083 · l'utilisateur · §3
- **Décidé** : au Suivi des affaires, les affaires liées se suivent sous une ligne « n affaires liées » ; « Fusionner » (titre et description proposés par l'assistant, relus) fait absorber les autres par la plus ancienne, qui garde son numéro et reste ouverte ; « Ne pas fusionner » rend le tri par ancienneté et tait la fusion à la clôture.
- **Pourquoi** : demandé le 19/10/2026 ; « la plus ancienne absorbe » choisi parmi deux options le 20/10.
- **Écarté** : une affaire neuve qui absorberait les deux.
- **Tenu par** : `test_fusion_en_cours.py`, `e2e/suivi-affaires.spec.ts`.

### n° 71 · en vigueur — Au reporting, l'affaire dit son état de suivi et « qui la lit » comme sur la page Affaires
20/10/2026 · #2089 · l'utilisateur · §3
- **Décidé** : sous le titre de chaque affaire du Suivi (tableau, CR global, relecture, PDF), l'état de suivi en vignette et la pastille « qui la lit » de la page Affaires (`PastilleLecture`) ; au PDF, son mot : le libellé court de la pastille servie (`lecture_du_ticket(t).court`, `utils/lecture_pastille`, #2669).
- **Pourquoi** : « la vignette Privé/public n'est pas un bon choix : reprendre l'objet destinataires tel qu'il apparaît sur la page affaire ».
- **Écarté** : la vignette Public / Privé (n° 68).
- **Tenu par** : `test_lecture_au_pdf.py`.

### n° 72 · en vigueur — Le PDF du point : la maquette B, et « Exporter en PDF » le tire pendant un point
20/10/2026 · #2089 · l'utilisateur, sur maquette · §3
- **Décidé** : le rapport « Exporter en PDF » du Suivi, augmenté : le point (Quand / Où / Qui) et un cartouche de validations en tête, chiffres et répartitions, chaque affaire abordée avec son résumé d'origine puis son CR dans la cellule, les non abordées à la fin ; pendant un point, « Exporter en PDF » rend ce document ; « Aperçu PDF » est retiré.
- **Pourquoi** : « reprendre uniquement celui de “exporter PDF” qui est chouette » ; B choisie parmi cinq maquettes, « bien conserver les résumés initiaux de chaque affaire après le titre ».
- **Écarté** : A (rapport puis CR en bande), C (deux colonnes), D (fiches), E (procès-verbal) ; le PDF de la v3.2.0 sans résumé ni âge.
- **Tenu par** : `test_points_conseil_expedition.py`.

### n° 73 · en vigueur — L'affaire dépliée : La demande, La suite, Comptes rendus, La synthèse
21/10/2026 · non retrouvé · l'utilisateur · §3
- **Décidé** : les étapes d'une affaire dépliée se suivent toujours dans cet ordre — La demande · La suite · Comptes rendus (s'il y en a de validés) · La synthèse (si l'affaire close en a une) —, dans la liste Affaires comme au fil (`CorpsCarteTicket`, n° 66).
- **Pourquoi** : « adopte l'ordre suivant des sections (mémorise-le) » — c'était déjà l'ordre rendu (#2042), jamais écrit comme une décision.
- **Tenu par** : `e2e/fil-rubriques-affaire.spec.ts` (mêmes titres, même ordre au fil et dans la liste) — aucun contrôle ne fige l'ordre lui-même.

### n° 74 · remplacé par n° 96 — Toute affaire close reçoit sa synthèse, quelle que soit sa catégorie
21/10/2026 · non retrouvé · l'utilisateur, sur recommandation · §3
- **Décidé** : une affaire résolue ou annulée — à sa carte, par une Suite ou à la validation d'un point CS / Syndic — reçoit sa synthèse IA une demi-heure plus tard, toutes catégories ; seule l'annexe vide d'un point, annulée d'office, n'en reçoit pas. Le carnet ne range toujours que les catégories du bâti. Les affaires closes par un point déjà validé ont été rattrapées (migration 0306).
- **Pourquoi** : une question et une nuisance closes au point du 19/10/2026 n'ont pas eu de synthèse, et l'utilisateur l'a lu comme une anomalie : « la clôture d'une affaire doit lancer le traitement IA de synthèse ». Remplace « uniquement les affaires du carnet sont éligibles » (03/10/2026, #1643).
- **Écarté** : le carnet, plus toute affaire close en point (deux règles : une même question aurait une synthèse close en point, aucune close depuis sa carte).
- **Tenu par** : `test_synthese_eligibilite.py`, `test_points_conseil_etats.py`.

### n° 75 · en vigueur — Admin rangé par niveau : six groupes, deux rangées
21/10/2026 · #2062 · l'utilisateur, sur maquette · §4, §9
- **Décidé** : six groupes aux noms inchangés — 👥 Personnes, 📥 Imports, 🏢 Copropriété, 🔌 Services, 🎨 Présentation, 🛠 Exploitation ; variante A : une rangée de groupes, puis les onglets du groupe actif (`BarreOnglets`) ; l'Exploitation visible de l'administrateur ET de l'opérateur, ce sont ses onglets qui se réservent (Installation et Installations à l'opérateur, Maintenance aux deux) ; un seul onglet Imports, la source en pastilles ; « Paramétrage site » scindé en Copropriété › Fonctionnement et Présentation › Connexion et pied de page ; chaque ancienne adresse `?onglet=` reste servie.
- **Pourquoi** : dix-neuf onglets en deux rangées sans ordre de niveau ; maquette validée le 21/10/2026, avec la correction de la relecture (un groupe Exploitation caché à l'administrateur lui aurait retiré Maintenance).
- **Écarté** : la variante B (colonne au bureau, sélecteur au téléphone : un composant neuf) ; trois onglets d'import ; l'Exploitation réservée à l'opérateur.
- **Tenu par** : `e2e/admin-groupes.spec.ts`, `npm run lint:onglets-reserves`, `npm run lint:routes`.

### n° 76 · en vigueur — Le texte au téléphone : racine à 14 px, champs à 16 px
23/10/2026 · #2165, #2166 · l'utilisateur, sur maquette · §18
- **Décidé** : la racine s'écrit en POURCENTAGE — `100 %` au bureau, `87,5 %` sous 768 px (14 px au réglage par défaut) ; tout champ de saisie prend `--fs-saisie-tactile` (16 px) au téléphone.
- **Pourquoi** : la racine était à 12 px sur téléphone depuis la v1.0.0, jamais arbitrée — texte de lecture à 10,8 px, plus petit cran à 8,6, et iOS zoomait à chaque appui dans un champ ; `16px` au bureau écrasait la taille choisie dans le navigateur (audit `apple-design`). Maquette A / B / C sur trois écrans, B retenue.
- **Écarté** : 16 px au téléphone (C : la rangée « Nature » déborde, « NEW » passe sous le titre, moins d'affaires par écran) ; garder 12 px (A).
- **Tenu par** : `npm run lint:taille-racine`, `e2e/taille-texte.spec.ts`.

### n° 77 · en vigueur — Une fusion refusée pour fuite de lecture se concilie, par le nom
27/10/2026 · #2268 · l'utilisateur · §3, §14 bis
- **Décidé** : le refus de #1704 (un lecteur de la principale ne lisait pas l'absorbée) ne s'arrête plus à un message : la boîte montre l'ÉCART (périmètre, Destinataires, accès) et trois options — **inverser** (l'autre absorbe ; hors clôture), **restreindre** (ce que les deux avaient en commun), **élargir** (l'union ; impossible si l'une est confidentielle). Toute option qui ferait lire à quelqu'un ce qu'il ne lisait pas NOMME ces personnes et se confirme par leur liste exacte — le serveur recalcule et refuse (409) si elle a changé.
- **Pourquoi** : « la fusion est parfois refusée car une section diffère, notamment le périmètre » — le conseil n'avait que « renoncer ». L'invariant de #1704 (personne ne lit sans l'avoir lu) devient une décision nominative, jamais un contournement silencieux. Les chiffres sont MESURÉS par `ticket_visible` sur la principale modifiée à blanc, jamais calculés à part.
- **Écarté** : élargir en bloc sans noms ; ouvrir une affaire confidentielle ; inverser à la clôture (l'affaire qu'on clôt porte le bilan, #1704).
- **Tenu par** : `api/tests/test_fusion_conciliation.py`, `e2e/fusion-conciliation.spec.ts`, `test_journal_securite.py` (geste sensible `fusion_conciliation`).

### n° 78 · en vigueur — L'échelle des titres, des pictogrammes et des chiffres
30/10/2026 · #2313 · l'utilisateur, sur maquette · §18
- **Décidé** : sept jetons s'ajoutent à `socle.css` — `--fs-3xs` (0,65, cran micro), `--fs-titre` (1,15) et `--fs-titre-page` (1,5), `--fs-picto-sm/-/-lg/-xl` (1,25 · 1,5 · 2 · 2,5), `--fs-chiffre-grand` (2) ; les 43 tailles restantes s'y rangent, aucune ne baisse, aucune exception. Le plafond des tailles passe à zéro.
- **Pourquoi** : au-dessus de 1,1 rem l'échelle n'avait pas de cran, et cinq h1 avaient quatre tailles ; chaque valeur rendue avant/après, en clair et en sombre, sur maquette.
- **Écarté** : le cran supérieur strict sous 1 rem (0,6 → 0,72, +20 %) ; tout ramener à `--fs-chiffre` (les KPI à 2 rem perdaient 20 %) ; déclarer les icônes hors du contrôle.
- **Tenu par** : `npm run lint:charte-valeurs` (`PLAFOND.tailles = 0`).

### n° 79 · en vigueur — L'action d'un onglet d'Admin : sur sa rangée, à gauche, au-dessus de la recherche
01/11/2026 · — · l'utilisateur, à l'écran · §5 bis, §13
- **Décidé** : un onglet d'Admin qui crée et liste (Périmètres, Équipements) pose `BoutonNouveau` dans `.actions-onglet` — sa propre rangée, À GAUCHE —, puis la recherche dans `ReglagesListe`, puis le formulaire, puis la liste. Périmètres reçoit la recherche standard ; un nœud trouvé garde ses ancêtres (`rechercherDansArbre`).
- **Pourquoi** : « le bouton et le champ Recherche ne sont pas alignés » — posés côte à côte dans une rangée flex, le libellé RECHERCHE et l'aide de `ChampRecherche` décalaient la saisie sous le bouton ; Périmètres n'avait pas de recherche. À droite (la place de l'action dans `EntetePage`), le bouton tombait 100 px au-delà de la saisie plafonnée à 52 rem : à gauche, il partage l'axe du libellé et de la liste.
- **Écarté** : le bouton dans la rangée de la recherche (troisième colonne de `ReglagesListe`, que nulle autre page n'a) ; le bouton dans l'en-tête « Paramétrage » (partagé par vingt onglets, la page est à son plafond de lignes) ; à droite.
- **Tenu par** : `e2e/admin-actions-recherche.spec.ts`.

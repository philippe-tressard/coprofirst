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
les suivants ici. D'où l'astérisque des deux commandes. Une tranche se ferme quand ce
fichier atteint à nouveau 500 lignes ; `lint:arbitrages` lit les deux (`TRANCHES`).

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

### n° 80 · en vigueur — La saisie d'une affaire : Essentielle ou Complète, et « Plus de détails »
08/11/2026 · #2595 · l'utilisateur · §0
- **Décidé** : deux saisies du même formulaire, réglées au Profil sur le COMPTE (`NULL` = Essentielle, pour tous les rôles, calculé par l'API — « Selon mon rôle » retiré le 08/11/2026 sur demande de l'utilisateur : deux pastilles, Essentielle et Complète). En Essentielle, les sections non essentielles pour la catégorie (`SECTIONS_ESSENTIELLES_PAR_CATEGORIE`) se rangent, à leur rang, dans UN groupe plié en fin de formulaire, « Plus de détails (n sections) » ; celles que la nature ou le rôle éteint n'y paraissent pas. Le groupe s'ouvre d'office en correction si une section rangée porte une valeur. Une phrase discrète en tête du formulaire dit la saisie et renvoie au Profil.
- **Pourquoi** : « rendre plus facile la saisie d'une nouvelle affaire » — les champs essentiels d'abord, par type d'affaire. Les sections grisées du n° 51 resteraient 8 à 10 à l'écran : rien ne serait simplifié.
- **Écarté** : les sections grisées à leur rang (n° 51 reste en vigueur pour la saisie Complète et pour les sections sans objet selon la nature) ; un défaut écrit à l'inscription ; « Selon mon rôle » (Complète d'office pour le conseil, retiré le 08/11/2026) ; un mode par appareil (cookie, comme le thème) ; « Simplifiée / Standard » (« simplifiée » sous-entend que l'autre est compliquée).
- **Tenu par** : `api/tests/test_saisie_affaire.py`, `test_saisie_affaire_concordance.py` (table du front ⇄ de l'API), `e2e/saisie-affaire.spec.ts`.

### n° 81 · en vigueur — Au fil, une affaire datée porte sa vignette d'ÉCHÉANCE dans la gouttière
10/11/2026 · — · l'utilisateur, sur maquette (C « Échéance », parmi cinq) · §3
- **Décidé** : la gouttière d'une carte du fil dont l'affaire a une date se lit de haut en bas — l'heure de la nouvelle, le classement (« CAL. »), puis la vignette : le DÉLAI d'abord (« J-8 », « Jour J », « En cours », « Passé »), la ou les dates dessous (« mar. 17 nov. », puis « → 19 nov. » si la fin tombe un autre jour). Une affaire CLOSE n'a plus de délai, la date seule. Au téléphone, la vignette se couche sur la ligne de la gouttière. Le délai est SERVI (`meta.affaire.echeance`, `utils/echeance_affaire`, jours civils de Paris) ; l'écran ne compte pas les jours.
- **Pourquoi** : « fais apparaître la ou les dates en vignette » — la carte disait quand on en avait parlé, pas quand ça se passe ; le délai répond d'abord à « est-ce bientôt ? ».
- **Écarté** : A, la feuille d'éphéméride (un étage de plus, une plage l'élargit) ; B, la pastille teintée (peu de relief) ; D, la frise (la plus haute) ; E, l'icône qui porte le jour (dérogeait à l'ordre demandé, « +1 » pour une plage) ; un délai compté dans l'écran (l'app iOS ne l'aurait pas, #2501).
- **Tenu par** : `api/tests/test_echeance_affaire.py`, `front/e2e/echeance-gouttiere-fil.spec.ts`.

### n° 82 · en vigueur — Le périmètre s'arrête au niveau 3, et le sélecteur y descend
10/11/2026 · #2626 · l'utilisateur, capture d'Admin › Périmètres à l'appui · §2
- **Décidé** : l'arborescence compte trois niveaux au plus — « Bâtiment 1 » (1), « Logement » (2), « Terrasses Balcons » (3) ; un regroupement racine (« Bâtiments ») ne compte pas. Le serveur refuse tout geste qui poserait un niveau 4 (création, parent ou `selectionnable` modifiés, flèche →, copie) et sert `niveau`, `niveaux_libres`, `hauteur` : l'écran retire « + » au niveau 3, grise la flèche, écarte les cibles de copie trop basses. Un nœud plus profond écrit avant la règle reste, sans bloquer le reste. Dans le formulaire, un niveau 2 qui a des espaces s'ouvre sur une seconde rangée « Préciser dans … », avec la même règle de clic, le même chevron et le même résumé qu'un bâtiment ; le libellé porte tout le chemin (« Bât. 1 › Logement › Terrasses Balcons »).
- **Pourquoi** : « interdire de niveau 4 ou plus » ; « autoriser un niveau 3 similaire au niveau précédent ». Qualifié par son seul parent, un espace de niveau 3 se lisait « Logement › Terrasses Balcons » dans tous les bâtiments — le défaut des toits du 18/08/2026, un niveau plus bas.
- **Écarté** : compter le regroupement (« Bâtiment 1 » serait au niveau 2) ; supprimer ou masquer les nœuds déjà trop profonds (aucun en production le 10/11/2026) ; une règle de clic propre au niveau 3.
- **Tenu par** : `api/tests/test_perimetres_niveaux.py`, `test_perimetre_label_batiment.py` et `npm run lint:libelle-perimetre` (même chaîne de niveau 3), `front/e2e/perimetre-niveau-3.spec.ts`.

### n° 83 · révisé — « Répondre » vit sous le fil des messages, « Ajouter une suite » s'écrit sur la carte
15/11/2026 · #2733 · l'utilisateur, sur maquette (A « Libellés écrits », parmi cinq, 14/11/2026, #2723) · §3
- **Décidé** : la carte d'une affaire porte « + Ajouter une suite » écrit (« Suite » sous 480 px), et plus aucune icône Répondre. Répondre (ou ↩️ Rouvrir la discussion) n'est offert que par le bouton sous le fil des messages de la page de l'affaire (`FilMessagesTicket`, règle `gesteReponse`). La liste n'ouvre plus le formulaire à distance (`?repondre=1` retiré).
- **Pourquoi** : « l'icône répondre et l'icône ajouter une suite sont trop confusantes ; j'ai par erreur fait répondre au lieu d'une suite » — deux icônes muettes côte à côte, même taille, même couleur.
- **Écarté** : B, Répondre en champ dans le fil (la tête garde « Suite » seul, à peu près ce qui est retenu, sans le champ toujours ouvert) ; C, un menu « + Ajouter » (un clic de plus pour les deux gestes courants) ; D, deux familles visuelles (deux codes à apprendre) ; E, le choix au moment d'écrire (un clic de plus, un défaut qui peut tromper). Remplace l'icône 💬 de la carte posée le 23/10/2026.
- **Tenu par** : `front/e2e/repondre-sous-le-fil.spec.ts`, `front/e2e/message-corriger-supprimer.spec.ts`.
- **Historique** : 16/12/2026 — « Répondre » revient sur la carte, écrit en toutes lettres sous chaque réponse de la Suite, et rouvre `?repondre=1` vers le formulaire sous le fil (n° 90) ; l'en-tête de carte reste sans icône Répondre.

### n° 84 · en vigueur — Le pliage, sans exception sur l'affaire
22/09/2026 · #1143 · l'utilisateur, à l'écran · §0 « Le pliage »
- **Décidé** : la règle du n° 46 reste (obligatoire → déplié, facultatif → plié, un écart exige `exceptionPliage`, une valeur autre que le défaut rouvre), mais l'affaire n'a plus aucune exception : Pièces jointes est PLIÉE comme toute section facultative (21/09), Au nom de DÉPLIÉE comme toute section obligatoire (22/09). Les exceptions d'autres entités se lisent dans leur déclaration (`exceptionPliage`, avec sa raison), jamais recopiées ici ni dans `SKILL.md`.
- **Pourquoi** : « pour éviter toute exception » ; une section marquée d'un astérisque qui arrive fermée demande de l'ouvrir pour voir qu'il n'y a rien à y faire, et un formulaire aux sections toutes ouvertes n'est pas lisible au pouce.
- **Écarté** : les deux exceptions du n° 46 (Au nom de pliée, Pièces jointes dépliée).
- **Tenu par** : `npm run lint:etats` (une exception qui manque ou qui ne sert plus échoue).
- **Historique** : entrée écrite le 23/11/2026 (#2966) — le changement du 21–22/09 n'en avait pas, et le n° 46 se lisait toujours comme en vigueur.

### n° 85 · en vigueur — Sur un fond sombre, le logo de sa variante sombre
09/11/2026 (v3.77.0) · #2612 · non retrouvé · non écrit dans `SKILL.md`
- **Décidé** : l'administration peut téléverser une seconde image, `site_logo_sombre` (`GET /config/logo?variante=sombre`), qui sert partout où le logo se pose sur un fond sombre — l'écran au thème sombre, l'en-tête des courriels, de la fiche arrivant et des affiches de hall, la page de garde et le menu du manuel ; l'onglet, l'icône de l'application et les rapports sur fond blanc gardent le logo. Sans aucun logo, le fond sombre reçoit le dessin neutre « Ivoire » ; un logo téléversé sans sa variante reste lui-même — on ne devine pas le dessin d'une résidence. « Sans exception » : toute surface sombre nouvelle suit la même règle.
- **Pourquoi** : un logo composé sur fond blanc porte ce fond avec lui ; au thème sombre, on voyait un cadre blanc.
- **Écarté** : non dit.
- **Tenu par** : aucun garde-fou nommé.
- **Historique** : entrée écrite le 23/11/2026 (#2980), d'après `api/app/utils/logo.py` et `routers/config_logo.py`.

### n° 86 · en vigueur — Télémétrie : « sans le gestionnaire », une case, et seulement si elle écarte quelque chose
03/10/2026 · #1652 · non retrouvé · non écrit dans `SKILL.md`
- **Décidé** : sur la rangée des vues de la télémétrie, une case à cocher « Sans le gestionnaire du site » écarte ses visites ; le serveur ne la propose que si elle écarte quelque chose (`filtre_gestionnaire.propose`, lu par `filtrePropose` dans `OngletTelemetrie.svelte`), sinon une ligne le dit (`gestionnaire_designe`) ; sur mobile, elle passe sous la rangée. « Indicateurs » et « Fréquentation » ne font qu'une section, dépliée à l'arrivée. Livré de v2.98.0 à v2.99.4.
- **Pourquoi** : non retrouvé.
- **Écarté** : deux pastilles « avec / sans » sur la rangée (v2.98.0), remplacées par la case.
- **Tenu par** : aucun garde-fou nommé.
- **Historique** : entrée écrite le 23/11/2026 (#2980), d'après le composant.

### n° 87 · en vigueur — Écrans non visités : vues Mois et Année seulement
04/10/2026 · #1630 · non retrouvé · non écrit dans `SKILL.md`
- **Décidé** : la liste des écrans non visités ne s'affiche que sur les vues Mois et Année de la fréquentation (`FrequentationTelemetrie.svelte`, `EcransNonVisites.svelte`).
- **Pourquoi** : sur une journée, presque tout écran est « non visité » (commentaire de `FrequentationTelemetrie.svelte`). Livré en v2.102.0.
- **Écarté** : non retrouvé.
- **Tenu par** : aucun garde-fou nommé.
- **Historique** : entrée écrite le 23/11/2026 (#2980), d'après les composants.

### n° 88 · révisé — Fiche d'accueil : cartes à bandeau, un nom par ligne
27/11/2026 · #3144 · l'utilisateur, sur maquette (E4 « Bandeau de bâtiment », parmi cinq), puis sur la fiche d'une installation réelle · non écrit dans `SKILL.md` (document imprimé, pas un écran)
- **Décidé** : le conseil et le syndic s'impriment en cartes blanches à bandeau, d'**une seule couleur** (la principale de la palette) — le bâtiment pour le conseil, la **fonction** du contact pour le syndic. Un membre du conseil s'écrit en trois lignes : nom, étage en toutes lettres (« 2ème étage »), puis son rôle en **vignette** (« Gestionnaire du site », « Président ») ; le contact principal du syndic porte la vignette « Interlocuteur principal ». **Chacun, conseil ou syndic, a sa photo devant son nom quand il en a une**, comme à l'Annuaire ; sans photo, rien — pas de pastille d'initiales. Le cabinet et son adresse montent dans le titre de section. **Un nom s'écrit en entier, sur une ligne** : **une** taille pour tous les noms du document, conseil **et** syndic, la plus grande où chacun tient dans sa carte, photo comprise (14,5 px au plus, 12,5 px au moins) ; jamais d'initiale à la place du prénom ; un nom qui ne tient pas même au plancher passe à la ligne plutôt que d'être coupé. La place que la page laisse libre se partage en **air avant le conseil, le syndic et les consignes** (marge `auto`), jamais un écart fixe qui ferait déborder la feuille. Les vignettes sont en 9 px, seule exception au plancher de 10,5 px de #2776.
- **Pourquoi** : les noms du conseil « ne ressortaient pas, écrasés avec le reste » ; une maquette sur la fiche réelle a montré qu'en 14,5 px les noms longs passaient à la ligne, et qu'un nom coupé sur deux lignes se lit mal sur papier.
- **Écarté** : le prénom réduit à son initiale quand la photo serre le nom, et une taille par rangée (#3144 → #3151 : « tout doit être identique en termes de police ») ; une teinte par bâtiment (les couleurs du rang dans l'arbre — trop de couleurs sur une feuille) ; noms à 14,5 px quitte à passer à la ligne ; le mot « Étage » devant le numéro seul (« Étage 2ème ») ; le rôle en texte gris italique ; l'étoile ★ devant le contact principal ; un bandeau « Syndic » sur chaque carte ; une carte « Astreinte » (aucune donnée ne la nourrit).
- **Tenu par** : `test_fiche_arrivant_noms.py` (une taille pour le conseil et le syndic, aucun prénom abrégé, passage à la ligne, trois lignes, bandeau et vignette du syndic, la photo de chacun et la place qu'elle prend au nom) ; `test_fiche_arrivant_lisible.py` (`SOUS_LE_PLANCHER`, le plancher des noms, l'air avant les sections).
- **Historique** : entrée écrite avec le lot. 28/11/2026 (#3151) — plus d'initiale, une seule taille de nom pour le conseil et le syndic, photo comprise ; la place libre aère les sections, validé sur capture par l'utilisateur. 12/12/2026 (#3379) — la photo n'était montrée que pour le gestionnaire du site : elle l'est pour tout membre du conseil et tout contact du syndic qui en a une (l'utilisateur : « la photo du CS et du syndic si dispo »).

### n° 89 · en vigueur — Affaire et actualité : un menu « Partager » à la place du 🔗, qui porte l'agenda
28/11/2026 · #3164 · l'utilisateur, sur maquette (H « Partager », parmi dix — https://claude.ai/artifact/RQNbLzLLpGYT6qaFGbUsjd) · §3 « La carte d'AFFAIRE »
- **Décidé** : sur la carte d'une affaire — **toutes**, datées ou non — et sur celle d'une actualité (une affaire, montrée dans la même liste : étendu par Claude pour que la rangée reste la même, à confirmer à l'écran), l'icône « Partager » (`MenuPartage`) tient la place du 🔗 (n° 5) et ouvre : copier le lien, l'envoyer par courriel, puis, pour une affaire que le serveur propose (`agenda_propose` : datée, ni close ni annulée, pas finie), « Ajouter à <l'agenda de l'appareil> » et « Autre agenda… ». Par défaut : Calendrier (fichier `.ics`) sur iPhone, iPad et Safari sur Mac, Google Agenda sur Android, le fichier `.ics` ailleurs (« mon agenda », que le navigateur télécharge) ; puis Google, Outlook.com, Microsoft 365, Yahoo, le fichier. Bulle née de l'icône au bureau ; feuille montée du bas, sur un voile, sous 480 px. Une affaire réservée au conseil n'emporte que titre, dates et lien ; Google et Outlook en ligne reçoivent la description tronquée.
- **Pourquoi** : « ajouter à son agenda, par défaut celui de sa plateforme, mais les autres aussi, avec le maximum d'infos » ; H garde la rangée d'actions à sa longueur et regroupe ce qui fait SORTIR l'affaire.
- **Écarté** : neuf maquettes — une icône de plus après 🔗 (A, et J « choisir une fois puis un clic », recommandée), la vignette d'échéance cliquable (B), un bouton scindé à libellé (C), la liste toujours ouverte (D), un aperçu complet avant l'ajout (E), un bouton dans le corps (F), une capsule en dernière ligne (G), un bandeau d'invitation (I). Le 🔗 en un clic sur l'affaire (le prix de H, accepté). Les autres publications gardent le 🔗 (n° 5).
- **Tenu par** : `e2e/agenda-affaire.spec.ts`, `e2e/partage-courriel-champ.spec.ts` ; `api/tests/test_rendez_vous_agenda.py` (échappement, réservée au conseil, 403, 404) ; `npm run lint:regles-partagees` (la règle `agenda_propose`, servie avec l'affaire).

### n° 90 · en vigueur — « Répondre » s'écrit sous chaque réponse de la Suite
16/12/2026 · #3622 · l'utilisateur, sur maquette (2 « Lien sous le message », parmi quatre) · §3 « La carte d'AFFAIRE »
- **Décidé** : dans la Suite d'une affaire, sous chaque entrée de type réponse (un message de la discussion), un lien écrit « 💬 Répondre » (« ↩️ Rouvrir la discussion » sur une affaire close ; rien sur une affaire absorbée ni une actualité : `gesteReponse`). Il mène à la page de l'affaire, formulaire de réponse ouvert sous le fil, curseur dans le texte (`lienRepondre`, paramètre `repondre`, retiré à l'arrivée). Le bouton sous le fil des messages reste ; l'en-tête de carte ne reprend aucune icône Répondre (n° 83).
- **Pourquoi** : un résident a répondu dans la Suite d'une affaire du conseil ; l'auteur a cherché deux fois sur la carte comment lui répondre, sans trouver le bouton, qui ne vit que sur la page de l'affaire.
- **Écarté** : 1, une icône à côté du drapeau (muette, aussi peu visible qu'avant) ; 3, un bouton unique en bas de la Suite (loin du message auquel on répond) ; 4, la réponse écrite sur place dans la carte (un second endroit où écrire une réponse, à tenir à parité avec la page).
- **Tenu par** : `front/e2e/repondre-depuis-la-suite.spec.ts`, `front/e2e/repondre-sous-le-fil.spec.ts`.

### n° 91 · en vigueur — L'écran dit « Dossier », plus « Affaire »
16/12/2026 · #3643 · l'utilisateur · §15
- **Décidé** : l'objet suivi s'appelle « dossier » partout où on le lit — écran, courriels, cloches, PDF, manuel, README, messages de l'API, prompts de l'assistant, textes livrés en base (migration 0363) —, accords et pronoms au masculin (« Nouveau dossier », « dossier clos », « Lié au dossier »). Le mot vient toujours de la déclaration (`#lib/entites/ticket.ts`, n° 49), qui garde « affaire » dans `libelleAbandonne`. Les états communs à l'actualité et au dossier se disent en tampons invariables : « Épinglé », « Urgent », « Archivé » ; l'abrégé de gouttière devient « DOSS. » ; le dossier se lit « qui le lit », l'actualité « qui la lit ». « Dossier IMAP » devient « Répertoire IMAP ». Restent : les identifiants (`affaire`, `/suivi-affaires`, `TK-…`), l'adresse `affaire@`, la clé `affaire` du glossaire, et le mot dans l'historique déjà écrit ; les sujets « Affaire #TK-… » déjà partis restent reconnus à la relève.
- **Pourquoi** : « affaire » porte des sens parasites (commerciale, judiciaire, « une bonne affaire ») ; « dossier » est le mot du syndic et de la copropriété.
- **Écarté** : garder « affaire ».
- **Tenu par** : `npm run lint:vocabulaire-ecran` (le mot abandonné compris), `api/tests/test_vocabulaire_dossier.py` (code de l'API, catalogue des messages, manuel, README), `test_courriel_reponse_ticket.py` (les trois mots du sujet relevés).

### n° 92 · révisé — Badges et TC : la règle de la copropriété, ses exceptions, un commentaire
18/12/2026 · — · l'utilisateur · §15
- **Décidé** : un nouveau badge Vigik ouvre le ou les bâtiments des lots de son porteur (les logements ; une annexe ouvre sa circulation), plus les accès fixes des badges ; une nouvelle télécommande ouvre les accès fixes des télécommandes. Les accès fixes se règlent par copropriété dans Admin › Copropriété › Périmètres (case « Accès fixes »), jamais en dur. Deux exceptions du conseil, cumulées : le profil du porteur (un lot du conseil n'est pas en « excès ») et la case « Exception décidée par le conseil syndical » posée sur l'objet — ni complété, ni jugé, rangé parmi les exceptions du constat. Un champ « Commentaire » (section Description du cadre, pliée) note un motif ou une difficulté, lu par le conseil seul. Dans le tableau, il prend **sa propre ligne**, pleine largeur, sous l'accès et au-dessus du filet, seulement s'il est rempli — jamais une colonne ; en correction, elle se tait.
- **Pourquoi** : la règle variait d'une copropriété à l'autre, et le constat exigeait déjà les bâtiments de tous les lots que la déduction refusait de poser (« deux bâtiments = on ne sait pas »).
- **Remplace** : « deux bâtiments rendent *on ne sait pas* » (#953) et « proposer, jamais poser » pour les bâtiments des logements (25/10/2026, #2217) ; la section Description de l'accès, « sans objet » depuis #1329.
- **Tenu par** : `api/tests/test_acces_exceptions_cs.py`, `test_acces_constats_telecommandes.py`, `test_acces_portillons.py`, `front/e2e/portes-badge.spec.ts`, `front/e2e/commentaire-sous-ligne.spec.ts`.
- **Historique** : 18/12/2026 — le commentaire quitte sa colonne pour une ligne sous l'accès (l'utilisateur, sur capture : la colonne prenait la place des autres).


### n° 93 · révisé — Épinglé et urgent se lisent pareil à l'accueil et dans Dossiers
18/12/2026 · — · l'utilisateur, sur capture · §3 Règles
- **Décidé** : le liseré rouge d'une carte dit l'urgence de l'affaire (`urgente`, servi) — la même règle sur la carte du Fil (`FluxCard`) que sur celles de la liste (`CarteTicket`, `CarteActualite`) ; le registre (#3169) range la carte dans un bandeau, il ne colore pas son bord. L'épinglé se dit une fois, par la pastille « 📌 Épinglé » : l'épingle flottante (`.pin-badge`) que seule l'actualité portait est retirée. Un dossier épinglé échappe à la fenêtre du Fil comme une actualité : il reste au bandeau « Épinglé » tant qu'il n'est pas clos.
- **Pourquoi** : le même dossier épinglé et urgent avait le liseré dans Dossiers et pas à l'accueil, qui montrait pourtant sa pastille « ⚡ Urgent » ; seule l'actualité épinglée portait l'épingle flottante, en plus de sa pastille.
- **Écarté** : poser l'épingle flottante aussi sur les dossiers (l'épinglé dit deux fois) ; colorer le bord selon le registre dans la liste.
- **Tenu par** : `front/e2e/epingle-urgence-deux-rendus.spec.ts`, `api/tests/test_registre_fil_http.py`.
- **Historique** : 18/12/2026, même soir (#3713) — la pastille seule ne suffisait pas à la liste : la liste Dossiers regroupe aussi ses épinglées sous le bandeau de l'accueil (n° 94). La carte, elle, dit toujours l'épinglé une fois, par sa pastille.

### n° 94 · en vigueur — Dossiers regroupe ses épinglées sous le bandeau « Épinglé » de l'accueil
18/12/2026 · #3713 · l'utilisateur, sur capture (le constat) ; règle dérivée (le regroupement) · §6 Listes
- **Décidé** : l'onglet Liste de Dossiers montre ses affaires épinglées en tête, sous le bandeau « 📌 Épinglé » de l'accueil — un seul composant, `BandeauEpingle` —, le reste après lui ; l'option décide (`epingleesEnTete`), jamais l'ordre reçu. Pas de bandeau dans une recherche (la liste suit la pertinence), aux Archives, au Kanban ni sur la page d'un dossier. La pastille « 📌 Épinglé » reste sur chaque carte. Le bouton des options garde son sens : il ouvre le panneau, `aria-pressed` y dit « panneau ouvert ».
- **Pourquoi** : « On ne comprend pas que ces 2 affaires sont épinglées » — la liste les tenait en tête sans le dire, et le retrait de l'épingle flottante (n° 93) avait ôté le seul signal fort, qui ne valait que pour les actualités.
- **Écarté** : un état « épinglé » du bouton des options (icône pleine, `aria-pressed`, « Désépingler ») — il n'apparaît que si une option est active, il ne désépingle pas, et `aria-pressed` y dit déjà le panneau ouvert ; un intitulé propre à la liste (« Épinglés ») — les deux écrans diraient la même chose de deux façons.
- **Tenu par** : `front/e2e/epingle-urgence-deux-rendus.spec.ts`.

### n° 95 · en vigueur — Le nombre de suites d'un dossier se lit dans sa gouttière
21/12/2026 · #3853 · l'utilisateur, sur maquette (B « Gouttière », parmi cinq) · §3
- **Décidé** : la carte repliée d'un dossier dit combien de suites il porte, dans sa gouttière, sous le classement — et sous la vignette d'échéance au Fil (n° 81) : une pastille d'une ligne, horloge, nombre, « suite(s) », de la teinte de la carte (`SuitesGouttiere`). Au téléphone, elle se range sur la ligne de la gouttière. Le même composant sur les trois cartes : Fil (`FluxCard`), Dossiers (`CarteTicket`) et actualité de la liste (`CarteActualite`). Zéro suite : rien. Le nombre est SERVI pour le lecteur (`nombre_suites` ; au Fil, `meta.affaire.nombre_suites`, `utils/nombre_suites`) : le « La suite · n » de la carte dépliée, hors synthèse, sans ce que le lecteur a masqué ; l'écran ne compte rien.
- **Pourquoi** : « faire apparaître le nombre de suites sans avoir à ouvrir un dossier ». Sur trois étages (icône, nombre, mot), la pastille grandissait la carte basse : constatée à l'écran, elle passe sur une ligne.
- **Écarté** : A, une pastille « 4 suites » dans la dernière ligne (lue en dernier, mêlée aux autres) ; C, une bulle au bout du titre et « +2 nouvelles » (un suivi de lecture par personne, à chiffrer) ; D, la ligne « La suite · 4 · dernière le… » sous l'aperçu (une ligne de plus par carte) ; E, le compte accolé à « + Ajouter une suite » (contre le n° 83, deux formes selon le droit de répondre).
- **Tenu par** : `api/tests/test_nombre_suites.py` (fiche, liste et fil égaux au fil ouvert, masquage compris), `test_requetes_listes_affaires.py` (une requête pour toute la liste), `front/e2e/suites-gouttiere.spec.ts`.

### n° 96 · en vigueur — Toute affaire close reçoit sa synthèse, sauf un bug
21/12/2026 · #3848 · l'utilisateur · §3
- **Décidé** : la règle du n° 74 vaut toujours, à une exception : une affaire de catégorie Bug, résolue ou annulée, ne reçoit pas de synthèse IA — ni par la file, ni par le bouton du conseil. Une demande déjà en file pour un bug s'annule au passage suivant ; les synthèses de bugs déjà produites sont retirées comme par « Retirer la synthèse » — Suite supprimée, synthèse `annulee`, texte gardé en base (migration 0396, décidé le même jour : « les retirer »).
- **Pourquoi** : « pour la synthèse quand une affaire est terminée, ne la fais pas pour les affaires de type bug (ça n'a rien à voir avec les autres types d'affaires) » — un bug parle du site, pas de la résidence.
- **Écarté** : revenir à « les affaires du carnet seulement » (03/10/2026), que le n° 74 avait remplacé pour une bonne raison.
- **Tenu par** : `test_synthese_eligibilite.py` (`est_bug` lu dans `production` seulement ; un bug clos non produisible).

### n° 97 · en vigueur — Au fil, un bug s'efface : fond neutre, gouttière « BUG » grise
21/12/2026 · #3848 · l'utilisateur, parmi trois allures · §3
- **Décidé** : au fil d'activité (et à ses Archives), la carte d'une affaire Bug prend la forme de la carte archivée — fond neutre sans ombre, pleine au survol et dépliée (`CarteListe discret`, même classe `.attenue`) — et sa gouttière dit 🐛 « BUG » en gris (`--color-text-muted`) au lieu de la nature de l'affaire. La règle est servie (`meta.affaire.discret`, `nature_affaire.discret_au_fil`) : le site et les apps la lisent, aucun ne relit la catégorie. Le contenu de la carte ne change pas. Divergence déclarée (`standards/11` §14) : la liste Dossiers garde la carte pleine d'un bug, la demande portait sur le fil.
- **Pourquoi** : « ces affaires de type bug, pourrais-tu les distinguer plus discrètement dans le fil d'actualité ? » — elles avaient la carte d'un dossier, gouttière orange « DOSS. ».
- **Écarté** : la ligne compacte (titre et pastilles seuls, sans extrait ni vignette) ; la gouttière seule, carte pleine.
- **Tenu par** : `front/e2e/bug-discret-fil.spec.ts` (allure, gouttière, contraste clair et sombre), `api/tests/test_flux_pastilles.py`.

### n° 98 · en vigueur — Le conseil confie les badges du lot tant qu'aucun copropriétaire n'y est inscrit
23/12/2026 · #3934 · l'utilisateur · §15
- **Décidé** : dans Espace CS › Baux, chaque bail en cours a son bouton « 🔑 Accès », qui ouvre les badges du registre posés sur SON lot — le Vigik de l'appartement, la télécommande du parking —, plus ceux que le bail a déjà reçus d'un autre lot. Le conseil les remet au locataire et les reprend, « 🪄 Auto » compris, tant que le lot n'a aucun copropriétaire inscrit (`acces_par_le_conseil`, servi par `appartenance.conseil_decide_des_acces`) ; dès qu'un copropriétaire y est inscrit, la même fenêtre se lit sans case ni bouton, avec « il décide seul de ses badges ». Chaque remise et chaque retour garde son auteur et sa date (`remise_acces`) — la fin du bail aussi —, lus dans « 📁 Historique des badges », plié, au bas de la fenêtre, chez le conseil comme chez le copropriétaire. Chez le copropriétaire, un bail de parking montre l'avertissement Vigik PUIS ses télécommandes (l'avertissement les cachait).
- **Limite connue** : un lot à deux copropriétaires inscrits garde son bail sans bailleur ; ni le conseil ni eux n'y confient de badge. Aucun bail en cours ne s'y trouvait le 23/12/2026.
- **Pourquoi** : « par défaut c'est le CS, mais le copropriétaire est seul maître de ces infos », et « indiquer qui fait quoi pour ne pas perdre l'historique » — `modifie_par_id` ne garde que le dernier geste (n° 92).
- **Écarté** : un objet libre « Vigik » ou « Télécommande » dans l'inventaire du bail (il ne serait pas le badge du registre, et la fenêtre du locataire ne le verrait pas) ; les badges de tous les lots de la personne (elle se regroupe par nom, homonymes compris) ; le conseil décidant sur un lot à deux copropriétaires inscrits sans bailleur — on ne choisit pas pour eux.
- **Remplace** : l'e2e « sans bailleur inscrit, le bail n'offre pas les badges à confier » (#3778) ; le bouton « Accès » de l'en-tête de la personne, côté conseil, qui ouvrait les badges du membre du conseil lui-même.
- **Tenu par** : `api/tests/test_acces_par_le_conseil.py`, `front/e2e/badges-du-lot.spec.ts`.

### n° 99 · en vigueur — Le conseil accueille un locataire une fois, et choisit d'envoyer son nom au groupe
23/12/2026 · #3935 · l'utilisateur · §15
- **Décidé** : dans Espace CS › Baux, le bloc d'une personne porte « 👋 Message de bienvenue » : le texte de l'annonce d'arrivée, publié au fil d'actualité, et au groupe WhatsApp si la case est cochée — décochée par défaut. Une fois par PERSONNE, jamais par lot ni deux fois : le serveur retient l'envoi (`bienvenue_le`, lu sur tous ses baux) et refuse le second ; le bouton disparaît quand il a servi, quand le locataire a publié sa propre annonce, ou deux mois après sa plus ancienne entrée connue (#3973, demandé le 23/12/2026 ; `arrivee_ancienne`, servi, et le serveur refuse alors l’envoi ; une entrée inconnue laisse le bouton). Accueilli puis inscrit, il n'en publie pas une seconde (reconnu à son compte, à son nom complet ou, sans prénom saisi, à son nom de famille dans le même bâtiment). Le message dit le nom et le bâtiment du logement, jamais l'étage, le lot, le courriel ni le téléphone. L'auteur est le locataire s'il a un compte (il lit et corrige sa présentation), sinon le membre du conseil.
- **Lien du groupe** (23/12/2026, #3969, l'utilisateur) : il mène aux consignes de la résidence (`/consignes`, qui passe par la connexion), pas à la fiche de l'actualité, que le message dit déjà en entier.
- **Limite connue** : deux homonymes sans compte sont une seule personne, comme à l'écran ; supprimer le bail efface la mémoire de l'envoi ; sans compte, l'intéressé ne corrige pas l'annonce lui-même, il le demande au conseil.
- **Pourquoi** : « le CS peut émettre un message de bienvenue… dans le fil d'actualité, dans le WhatsApp (optionnel)… impossible de lancer ce message 2 fois de suite ».
- **Écarté** : un bouton par bail (trois lots, trois messages) ; le groupe coché d'office (lu par toute la résidence, le bâtiment visé n'y restreint rien) ; l'étage au groupe (la personne ne l'a donné que pour l'application).
- **Remplace** : « une annonce nominative n'a pas à quitter l'application » (`utils/annonce_arrivee`, #821) — vrai encore pour l'annonce que publie l'arrivant. La politique de confidentialité le dit (migration 0400).
- **Tenu par** : `api/tests/test_bienvenue_locataire.py`, `front/e2e/bienvenue-locataire.spec.ts`.

### n° 100 · en vigueur — Les badges se lisent et se déplacent sous leur bail
23/12/2026 · #3955 · l'utilisateur · §15
- **Décidé** : sous chaque bail en cours (Espace CS › Baux et Mes lots › Gestion locative), les Vigik et télécommandes du lot, avec où ils sont — « Chez locataire », « Chez bailleur » — et le geste qui les déplace : « Remettre au locataire », « Rendre au bailleur ». Mêmes droits que la fenêtre « 🔑 Accès » (n° 98), qui garde le choix parmi tous les lots et l'historique. Un badge « chez le locataire » que ne porte aucun bail (l'import, la déclaration du locataire) se remet et se rend depuis le bail de SON lot, et « Tout récupérer » le prend aussi : le bouton et la route visent le même ensemble, et l'avis dit ce que le serveur a rendu (#3962). La vignette d'un lot y dit sa nature — « Logement », comme « Cave » et « Parking » (`libelle_nature`). Les lots d'une personne se rangent logement d'abord, puis caves, puis parkings, par numéro dans chaque nature : l'ordre est SERVI (`utils/ordre_baux`).
- **Pourquoi** : « affiche les Vigik/TC déjà affectés, et donne la possibilité de les réaffecter au bailleur » ; ces badges hors bail étaient refusés, « Déjà affecté à un autre bail », alors qu'aucun bail ne les tenait.
- **Écarté** : ouvrir au conseil les lots dont un copropriétaire est inscrit (contre le n° 98) ; le type complet « Appartement – T3 » sur la vignette.
- **Tenu par** : `api/tests/test_badges_sous_le_bail.py`, `api/tests/test_ordre_baux.py`, `front/e2e/badges-du-lot.spec.ts`.

### n° 101 · en vigueur — La date d'entrée d'un bail est facultative
23/12/2026 · #3956 · l'utilisateur · §9
- **Décidé** : ni « Nouveau locataire » ni « Nouveau bail » n'exige la date d'entrée. Vide, elle s'affiche « non renseignée » et se complète au crayon, sur tous les baux de la personne où elle manque. L'API sert alors le jour de la saisie, avec `date_entree_connue` à faux : les apps publiées décodent une date obligatoire.
- **Pourquoi** : personne ne connaît l'arrivée des anciens locataires, et une date inventée passerait pour vraie.
- **Écarté** : une date approchée ou conventionnelle ; servir un vide, qui casserait les apps publiées.
- **Tenu par** : `api/tests/test_date_entree_facultative.py`, `front/e2e/nouvel-arrivant.spec.ts`.

### n° 102 · en vigueur — « En main » propose le locataire du bail, inscrit ou non
23/12/2026 · #3958 · l'utilisateur · §15
- **Décidé** : dans Espace CS › Badges & TC, « En main » propose d'abord les locataires de Baux — ceux du lot choisi, ou de tous les baux en cours sans lot choisi —, puis les comptes. Le conseil y consigne le locataire de TOUT lot, copropriétaire inscrit ou non ; la remise et le retour gardent leur auteur, le copropriétaire les lit et peut les défaire. Le badge porte le bail, qui sait le nom : le parc affiche « Chez le locataire — Nom ». Quand un arrivant remplace un locataire, les badges de l'ancien reviennent puis passent au nouveau, les deux gestes tracés ; un badge perdu ne suit pas. Le badge d'un lot suit le bail de CE lot, quel que soit le bail par lequel la personne l'a reçu (#3968) ; la même personne ressaisie garde tout ce qu'elle avait, et un badge rendu revient au bailleur du lot qu'il ouvre, s'il est connu. Enregistrer un badge que le locataire avait déjà avant son bail (l'import, la déclaration) le rattache au bail sans écrire de remise : rien n'a changé de main. L'ancien compte perd son lien au lot, sauf si c'est la même personne. À la fin d'un bail, les badges que le locataire avait avant lui (import, déclaration) reviennent aussi, jamais celui d'un autre compte ; supprimer un bail ne rend que les siens.
- **Pourquoi** : « En main : c'est un locataire, inscrit ou pas ; les locataires non inscrits n'apparaissent pas » ; et « quand un locataire est renouvelé, faire les mises à jour ».
- **Nuance** : le n° 98 garde sa règle sur l'écran Baux seulement.
- **Limite connue** : le conjoint inscrit d'un locataire remplacé garde son lien au lot, à retirer à la main ; un bailleur qui termine lui-même un bail récupère les badges de ce lot, et les remet lui-même au suivant ; sans compte sur les deux baux, « la même personne » est le même nom complet, comme à l'écran des baux — deux homonymes n'en font qu'une, et un logement et un parking aux noms de deux conjoints, ou saisis l'un sans prénom, en font deux : la télécommande remise par le bail du logement se reprend alors à la main.
- **Écarté** : limiter le geste aux lots sans copropriétaire inscrit ; laisser les badges au bailleur lors d'un remplacement par le conseil.
- **Tenu par** : `api/tests/test_acces_passation.py`, `api/tests/test_badge_suit_son_lot.py`, `front/e2e/badge-en-main-locataire.spec.ts`.

### n° 103 · en vigueur — Une personne sans compte a sa fiche
23/12/2026 · #3972 · l'utilisateur (la fiche) ; Claude (le reste, à confirmer) · §15
- **Décidé** : dans Espace CS › Fiches, le copropriétaire que seul le fichier des lots nomme et le locataire que seul un bail décrit ont une fiche — identité et contact, lots et liens, baux, badges et télécommandes, à vérifier —, sans les sections qui n'existent que par un compte. La recherche et chaque nom « Sans compte » y mènent. Son adresse porte une référence (`fichier-34`, `bail-12`), jamais le nom ; elle cesse de répondre quand la personne s'inscrit. Nommé par le seul fichier des lots, on est « Copropriétaire », jamais « résident » : le fichier ne le dit pas. **Confirmé par l'utilisateur le 23/12/2026** : « Badge » et « à vérifier » jugent aussi ces personnes dans la recherche, comme leur fiche ; #3921 les en écartait.
- **Pourquoi** : la recherche ouvrait la fiche d'un de ses lots, où « Autres lots » restait vide : on lisait qu'elle n'en avait qu'un.
- **Limite connue** : deux homonymes sans compte partagent une fiche, comme dans la recherche (#3921) : elle montre toutes leurs coordonnées et le dit dès qu'elle réunit plusieurs lots. Un compte au même nom, lié à un autre lot, est montré et lié (« Compte au même nom »), jamais tenu pour la même personne : le nom ne le prouve pas.
- **Écarté** : remplir seulement « Autres lots » sur la fiche du lot.
- **Remplace** : « sa ligne mène à la fiche de son premier lot » (#3921).
- **Tenu par** : `api/tests/test_fiches_cs_sans_compte.py`, `front/e2e/fiches-conseil-sans-compte.spec.ts`.

### n° 104 · en vigueur — Un lot se nomme par sa porte ou sa place, puis son numéro
23/12/2026 · #3975 · l'utilisateur, sur le format · §2
- **Décidé** : partout où un lot est nommé — « Place 50 (lot 490) », « Logement 321 (lot 312) » ; porte inconnue, « Cave (lot 417) » ; nom courant (#3959), « Local à vélos (lot 12) ». Porte égale au numéro : les deux se disent. Le nom est SERVI (`nom_du_lot`, `utils/libelles_lot`), dans la langue du lecteur, courriel et cloche compris ; le bâtiment s'y ajoute par `lotSitue` (`#lib/nom-lot`) : « Bât. 1 / Logement 321 (lot 312) ». « lot » et son numéro sont liés par une espace insécable : la ligne se coupe avant la parenthèse, jamais dedans (#3993). La vignette de nature du n° 100 disparaît à côté du nom, qui la dit déjà.
- **Divergences déclarées** : un tableau qui a une colonne par numéro (Admin › Lots, état descriptif) ; la case du plan des lots, où la place manque ; le rapprochement d'un fichier du syndic, qui ne connaît que le numéro de lot (`CorrectionImportLot`).
- **Pourquoi** : « à chaque fois que tu qualifies un bien, le référencer précisément » — l'écran disait « Bât. 1 / 490 » pour la place marquée 50 au sol.
- **Écarté** : « Lot : 490 / Réf : 50 » (deux étiquettes à déchiffrer, et le mot du lieu passe après celui de l'acte).
- **Tenu par** : `npm run lint:nom-lot`, `api/tests/test_nom_du_lot_source_unique.py`, `test_libelles_lot_servis.py`, `test_demande_badge_nomme_le_lot.py`, `front/e2e/lots-bailleur.spec.ts`.

### n° 105 · en vigueur — Un bail a la même carte pour le conseil, le bailleur et le locataire, et son historique
23/12/2026 · #3974 · l'utilisateur · §15
- **Décidé** : Espace CS › Baux, « Gestion locative » du bailleur et « Mes lots » du locataire rendent un bail par le même bloc (`BlocBail`) : lot, dates, badges, inventaire, « 📁 Historique du bail ». Le bailleur a les gestes du conseil sur ses seuls baux, sauf supprimer et accueillir ; « 🔑 Accès » est sur chaque bail, plus sur l'en-tête de la personne, où il n'ouvrait que le premier. Le locataire lit : tous ses baux, terminés compris, sans les notes du bailleur, ni son contact après la fin. Chaque geste garde son auteur et son heure (`geste_bail`), lus avec les badges (`remise_acces`) en une liste. Lecteurs : le bailleur (ses baux), le conseil (tous), le locataire (le sien). Le conseil garde ses gestes sur le bail d'un bailleur inscrit : « Garder, mais tracé » ; les badges restent au bailleur (n° 98). Tout s'efface trois ans après la fin du bail, `remise_acces` comprise ; un bail supprimé se relit aux Archives, « 📁 Baux supprimés ».
- **Pourquoi** : « la même UX que CS/BAUX sauf restreint aux lots appartenant au bailleur », « le bailleur est prioritaire », « un historique des actions en cas de litige ».
- **Limite connue** : l'historique commence à sa mise en service ; il dit qu'un nom, un contact ou une note a changé, jamais sa valeur ; corriger le nom du locataire, même d'une faute, coupe ce que le locataire lit d'avant, rien ne distinguant une faute d'un changement de personne.
- **Écarté** : garder l'historique sans fin, ou l'effacer avec le bail ; retirer au conseil ses gestes quand un bailleur est inscrit ; recopier le nom ou les notes dans l'historique.
- **Tenu par** : `api/tests/test_historique_bail.py`, `front/e2e/historique-bail.spec.ts`.

### n° 106 · en vigueur — Un plan se lit pareil dans « Mes lots », l'Espace CS et l'administration
23/12/2026 · #3990, #3992 · l'utilisateur · spec `plan-des-lots.md` §6
- **Décidé** : ESC et ASC sur le dessin, que la légende développe ; le lot en valeur doré, sa porte en rouge gras ; une flèche à l'entrée ; les côtés nommés autour du dessin ; le plan sous le texte, jamais à droite. Les étages se lisent de gauche à droite du plus bas au plus haut, sous-sols compris, et le plan s'ouvre au rez-de-chaussée ; un sous-sol commun est dans la rangée de chaque bâtiment. Une place dessinée avec une porte est un box, tracé entre des murs ; sans porte, une place ouverte. Un nom garde la même taille à l'écran quelle que soit l'étendue du plan.
- **Pourquoi** : « rendre cohérent toutes les pages relatives aux plans », « dans CS, l'ordre des étages n'est pas intuitif : de gauche à droite, démarre par le RdC », « même les SS ».
- **Divergences déclarées** : dans « Mes lots », les voisins sont muets, box compris (#3990) ; la vue Coupe garde le dernier étage en haut, comme un immeuble.
- **Écarté** : un champ « box » à saisir sur chaque place.
- **Tenu par** : `api/tests/test_plan_niveaux.py`, `api/tests/test_plan_mes_niveaux.py`, `front/e2e/plan-niveaux.spec.ts`, `front/e2e/plan-editeur.spec.ts`, `front/e2e/plan-mon-lot.spec.ts`.

### n° 107 · en vigueur — Un découpage proposé est un aperçu, et dit ce qu'il remplace
23/12/2026 · #3932 · l'utilisateur (proposer sans enregistrer, ne rien écraser sans le dire) ; Claude (la forme, à confirmer) · spec `plan-des-lots.md` §5
- **Décidé** : dans l'éditeur du plan, « Découper par les tantièmes » montre son résultat sur le plan pendant qu'on range les lots de chaque côté du couloir ; les outils et l'enregistrement attendent. Le nombre de zones remplacées est écrit au-dessus du bouton, qui change de nom : « Garder ce découpage » ou « Remplacer par ce découpage ». Gardé, c'est un seul geste à annuler, et rien ne part avant « Enregistrer ». L'ordre se règle par des boutons, au clavier comme à la souris.
- **Pourquoi** : une proposition est un premier jet ; on la juge dessinée, pas en chiffres.
- **Écarté** : une boîte de confirmation (elle cacherait le plan qu'on doit juger) ; le glisser-déposer des lots (rien au clavier).
- **Tenu par** : `front/e2e/plan-decoupage.spec.ts`, `api/tests/test_plan_proposition.py`, `api/tests/test_plan_decoupage.py`.

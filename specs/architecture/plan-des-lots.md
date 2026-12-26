# Plan des lots — situer chaque lot sur un plan à l'échelle, dans toute copropriété

> 🧭 **Cible, en conception** (23/12/2026, arbitrage de l'auteur : D29 de
> [`multi-coproprietes.md`](multi-coproprietes.md)). Comme cette dernière, ce fichier
> n'est pas historique : il se tient à jour à chaque arbitrage.

## 1. Le besoin, et ce que la maquette a appris

Le [schéma en coupe](../../api/app/utils/schema_coupe.py) (#3855) dit dans quel
bâtiment, à quel étage et par quelle circulation se trouve un lot. Il ne dit pas **où**
sur le palier, ni à quelle place exacte du sous-sol : l'ordre des cases n'est pas leur
position. La demande est d'aller jusqu'au plan, et de le faire **pour toute copropriété**,
pas seulement pour la résidence de référence.

Une maquette a été menée sur la résidence de référence (décembre 2026, hors dépôt : ses
données sont celles de la copropriété). Ce qu'elle a appris vaut pour toutes :

- **Le contour des bâtiments s'obtient sans saisie**, à partir de la seule adresse : la
  parcelle du cadastre, puis les bâtiments de la BD TOPO de l'IGN, au mètre près. Le
  contour officiel corrige les croquis : une façade dessinée en marches était un mur droit.
- **La disposition intérieure ne se trouve dans aucune donnée ouverte.** Il faut la
  saisir : qui est où, où sont les portes, les couloirs et les cages.
- **Un premier jet par les tantièmes est bon**, à quelques pour cent près sur un étage
  courant, **à condition de compter à part les balcons et les terrasses**. C'est un point
  de départ, jamais une mesure.
- **Un plan incendie ou un croquis annoté suffit** à poser un sous-sol, même si le plan
  incendie n'est pas à l'échelle. Les repères de l'occupant (« ce bâtiment commence
  derrière telle rangée de places ») recalent le tout en quelques échanges.
- **Les cages d'escalier et d'ascenseur se superposent** d'un niveau à l'autre : c'est le
  meilleur repère pour caler un sous-sol sous les étages.
- **Une photo aérienne** montre les terrasses d'un dernier étage en retrait.

## 2. Les règles

1. **Les données d'une copropriété restent dans sa base.** Contours, zones, portes,
   photos de plans : jamais dans le dépôt, la seed, un ticket ni un test. Le dépôt est
   public. Les tests emploient des géométries et des numéros fictifs. Chaque copropriété
   reste un caisson étanche (D3, D4).
2. **Seules des sources ouvertes servent** : la Base adresse nationale, le cadastre (API
   Carto de l'IGN), la BD TOPO et l'orthophotographie de l'IGN, sous Licence Ouverte 2.0.
   La mention de la source figure sur le plan. **Jamais les cartes ni les vues
   satellites de Google** : leurs conditions interdisent d'en extraire des contours.
   Les services sont appelés **par l'API, quand le gestionnaire du site le demande**,
   jamais à l'affichage. Seule l'adresse de la résidence part, et seule la géométrie est
   gardée. Comme tout service, il se désactive par copropriété (D6).
3. **Le plan montre une situation, jamais une personne.** Ni nom, ni occupant, ni
   tantième sur le plan, comme le schéma en coupe. Le plan entier est réservé au conseil et
   à l'administration ; un résident n'y lit que l'étage de ses propres lots, les autres lots
   y étant muets (§6). Un plan qui situe les box fermés et les locaux est une information
   sensible : toute ouverture plus large est une décision à part (§7).
4. **La règle d'affichage se calcule dans l'API.** Le site et l'app dessinent ce qu'elle
   sert : les mêmes zones, les mêmes libellés, la même mise en évidence.
5. **Le règlement de copropriété fait foi.** Lots, tantièmes et rattachements restent
   ceux de la base. Le plan les illustre sans rien créer : il porte la mention « plan
   indicatif ». Une zone ne change ni un lot ni une charge.
6. **Un lot non placé reste trouvable.** Le schéma en coupe demeure le repli, et la liste
   des lots non placés est un contrôle (§4).

## 3. Le modèle

Les géométries sont des **listes de points en mètres**, arrondies au centimètre : dans le
repère de la résidence pour les bâtiments, dans celui du niveau pour ses zones. Il n'y a pas
d'extension géographique dans PostgreSQL : un plan de résidence tient en quelques
centaines de points.

- **Le repère de la résidence** : un point d'origine (longitude, latitude) et un angle,
  choisi pour que la rue principale soit horizontale. Le passage aux coordonnées de l'IGN
  se fait une fois, à l'import.
- **`plan_batiment`** : le contour d'un bâtiment de la base, avec sa source (« IGN BD
  TOPO », identifiant de l'objet, date de lecture). Un bâtiment peut réunir deux objets
  de l'IGN.
- **`plan_niveau`** : un niveau, rattaché à un bâtiment, ou à aucun pour un sous-sol
  commun à plusieurs bâtiments. Il porte son étage (−2 … n) et son propre contour : un
  étage en retrait ou un sous-sol qui déborde des bâtiments n'a pas le contour du
  bâtiment. Il porte aussi les libellés d'orientation (la rue, le jardin, le parc).
  **Chaque niveau a son repère** (une origine et un angle), aligné sur les plus longs murs :
  des rectangles droits y restent droits, quel que soit l'angle de la résidence (#3931). Tourner
  ou situer à nouveau la résidence recale ces repères, sans toucher aux zones. Un niveau
  s'enregistre en entier, avec la **révision** lue : si quelqu'un d'autre l'a changé
  entre-temps, l'enregistrement est refusé.
- **`plan_zone`** : un polygone sur un niveau, de nature **lot**, **balcon ou
  terrasse**, ou **partie commune** (escalier, ascenseur, couloir, hall, rampe, sas, local technique).
  Une table de liaison la relie aux lots : une zone peut porter deux lots réunis, et un
  lot peut avoir plusieurs zones (le logement et sa terrasse). Elle porte une ou
  plusieurs **portes** (un point sur son bord). Un local technique porte un **nom** —
  « Poubelles », « Local vélos » —, jamais celui d'une personne (#3999).
- **Les signes** d'un niveau (`plan_niveau.signes`, `utils/plan/signes.py`, #3999) : des points
  posés sur le dessin — extincteur, bac à sable, plan incendie, bacs de tri, sortie du parking,
  qui montre une direction. Ni lot, ni surface, ni contrôle de cohérence.
- **`plan_photo`** (#3856) : les photos d'un niveau de sous-sol, désigné par son étage, ou d'un
  lot de sous-sol. La coupe existe sans niveau dessiné : la photo ne dépend donc pas de
  `plan_niveau`. Le fichier entre par la porte commune (`POST /uploads/fichier`), réencodé et
  sans métadonnées de lieu ; il se lit par son porteur (`visibility/fichiers`).
- **La colonne** : les escaliers et les ascenseurs de niveaux différents qui forment la même cage
  partagent un identifiant de colonne. Le contrôle vérifie qu'elles se superposent.

## 4. Les calculs de l'API

- **Lire un niveau** : ses zones, le numéro du lot et sa nature (logement, commerce,
  place ouverte, box, cave), ses portes, ses libellés. Rien de plus que le schéma en coupe.
- **Les contrôles de cohérence**, dans l'administration. Ce sont des alertes, jamais des
  refus :
  - les lots non placés ;
  - par niveau, l'écart entre la part de surface et la part de tantièmes de chaque lot,
    balcons comptés à moitié et terrasses à part, avec un seuil indicatif (15 %). Les
    tantièmes sont ceux de la clé de charges la plus large qui donne une part à **tous** les
    lots comparés ; sans une telle clé, l'alerte dit que la comparaison n'a pas eu lieu ;
  - une place loin de la circulation qui la dessert dans la base ;
  - une colonne dont les cages ne se superposent pas ;
  - deux zones qui se chevauchent, une zone qui sort du contour de son niveau.
- **Le découpage par les tantièmes** (`utils/plan/proposition.py`, `POST
  /plan/niveaux/{id}/decoupage`, réservé à l'administrateur). Il reçoit le dessin à l'écran et
  rend des zones ; il n'enregistre rien :
  - le couloir dessiné sépare deux rangées de lots ; les cages et toute autre zone sont
    contournées, et aucun lot n'enjambe une cage. Sans couloir, l'étage est une seule rangée ;
  - les surfaces suivent les tantièmes de la même clé que les contrôles, balcon compté à moitié,
    terrasse et jardin à part. L'écart annoncé est celui que les contrôles diront : même calcul
    (`utils/plan/tantiemes.py`) ;
  - ce qui empêche de tomber juste se dit, lot par lot : une cage au milieu d'une rangée, un
    étage trop étroit.

## 5. La saisie

1. **Situer la résidence** : à partir de l'adresse de la copropriété, l'API trouve la
   parcelle et ses bâtiments. Le gestionnaire du site rattache chaque contour à un
   bâtiment de la base, et peut en réunir deux.
2. **L'éditeur de zones**, au bureau, sous Admin › Lots :
   - dessiner et découper des rectangles, aimantés au contour et à une grille de 10 cm ;
   - copier un étage sur un autre, car les étages courants se ressemblent ;
   - reporter d'office une cage sur tous les niveaux de sa colonne ;
   - poser les portes ;
   - nommer un local technique, et poser les signes avec l'outil « Repère » (#3999) ;
   - rattacher chaque zone à ses lots.

   Sur mobile, le plan se consulte sans s'éditer.
3. **L'aide à la saisie** propose, l'humain valide :
   - un **découpage par les tantièmes** : les lots d'un étage, leur ordre le long du
     couloir, leurs tantièmes, d'où un premier découpage du contour. **Livré** (#3932), dans
     l'éditeur, « Découper par les tantièmes » : le plan en montre l'aperçu pendant qu'on range
     les lots. Une zone de lot déjà dessinée n'est remplacée que si son lot est dans le
     découpage, ou si elle n'en a aucun, et leur nombre est dit avant ; gardé, le découpage se
     reprend d'un « Annuler le dernier geste » et ne part qu'à l'enregistrement ;
   - ~~la lecture d'une photo de plan incendie ou de croquis, par l'IA~~ : **abandonnée le
     26/12/2026** (#3932). Le plan de l'immeuble partirait chez un fournisseur extérieur, pour
     un gain faible à côté du découpage. Aucun usage de l'IA ne lit un plan.

## 6. L'affichage

L'onglet du plan des lots gagne une vue **Plan** à côté de la vue **Coupe**. Le plan
montre un niveau à la fois, avec un sélecteur d'étage (du plus bas au plus haut, de gauche à
droite, ouvert au rez-de-chaussée), une échelle, la mention de la
source et le lot mis en évidence depuis sa fiche. Le dessin abrège l'escalier en « ESC » et
l'ascenseur en « ASC », que la légende développe. Une **flèche** marque l'entrée du bâtiment,
à tous ses étages : c'est la porte du hall posée sur la façade, sans autre saisie. Aux autres
étages que celui de la porte, elle est petite et grise, pour qu'on ne se croie pas au
rez-de-chaussée (#3999). Les couleurs distinguent les natures
de lot et les parties communes. Sur mobile, le plan se déplace et se zoome au doigt.
Le plan s'ouvre centré, à la taille de ce qui est dessiné : le sous-sol d'un seul bâtiment ne
s'affiche pas dans le cadre de toute la résidence. L'éditeur, lui, garde ce cadre entier, où
l'on dessine le bâtiment suivant (#3999).
La vue est une adresse (`?vue=plan|coupe`) ; un lot demandé que personne n'a dessiné ouvre la
coupe.

**Une même lecture partout** (#3992) : « Mes lots & accès », l'Espace CS et l'éditeur de
l'administration tracent par les mêmes composants (`ZoneTracee`, `ReperesPlan`, `CotesPlan`,
`EchellePlan`, `FlecheEntree`). Le lot en valeur est un aplat d'or au contour épais (fin dans « Mes lots »), sa porte en rouge gras ; les côtés
se nomment autour du dessin ; un texte garde la même taille à l'écran quelle que soit l'étendue
du plan. Une place de parking dessinée **avec une porte** est un **box**, tracé entre des
murs ; sans porte, un **parking** : rien de plus à saisir. Le lot en prend le nom partout — « Box 1 (lot 443) »,
« Parking 50 (lot 490) » (#4019) —, et la légende les distingue par le fond autant que par le trait. Pour situer
un lot (« Mes lots », fiche d'une personne), un niveau commun se montre sur la **portion** du bâtiment dont la
circulation le dessert (`portions`, servies — jamais le contour IGN du dessus), que le titre nomme ; deux signes voisins s'écartent pour se voir tous
les deux. Dans « Mes lots », un box voisin
reste muet comme les autres.

Le bâtiment d'un lot est le même sur tous les écrans (#4022) : celui de l'acte, sinon celui que sa
circulation dessert (`utils/batiment_du_lot`, servi en `batiment_situation`). L'échelle se lit sous
le dessin. Une pièce dessinée d'un seul tenant pour plusieurs lots — un local de caves — ne nomme
que ceux qu'on regarde, et l'écran dit que l'emplacement exact n'y figure pas (`partagee`) : jamais
avec qui la pièce est partagée.

**Les locaux et les signes** (#3999) : un local technique a sa teinte et s'écrit sous son nom ;
les signes sont des pictogrammes, rouges pour le matériel incendie, verts pour le tri et la
sortie, que la légende nomme. La lecture et l'éditeur les tracent par le même composant
(`SigneTrace`).

### Les photos des sous-sols (#3856)

Dans la vue Coupe, un appareil photo sur l'en-tête d'un sous-sol, ou accolé à la case d'une
place, ouvre ses photos sans quitter le schéma. Le conseil et l'administration les déposent et
les voient, eux seuls.

**Les plaques d'immatriculation** : une photo de parking peut en montrer une, qui est une donnée
personnelle. Les photos sont donc **réservées** au conseil, et l'écran **prévient** avant
l'envoi : cadrer sans plaque ni personne. Rien n'est flouté — une détection qui en manque une
promettrait à tort. Le jour où le schéma s'ouvrirait à d'autres lecteurs, ses photos ne
suivraient pas : ce serait une décision à part. « Mes lots » n'en montre aucune. La politique
de confidentialité le dit (texte accepté le 24/12/2026, `seed/contenus_legaux_photos.py`) :
changer qui les voit ou combien de temps on les garde, c'est aussi la changer.

### « Où se trouve mon lot » (#3990)

Dans « Mes lots & accès », la fiche d'un lot montre le plan de son niveau (arbitrage de
l'auteur, 23/12/2026), sous le texte et sur toute la largeur, le bâtiment et l'étage en gras
au-dessus. Mon lot y est un aplat d'or, qui se voit du premier coup d'œil, sous son
numéro seul, écrit gros, et sa porte en rouge gras. Son nom complet (« Logement 21 (lot 15) »,
`nom_du_lot`) se lit au survol, au focus ou au toucher, comme à l'Espace CS (`NomAuSurvol`). Le plan s'ouvre en entier, sauf si ce numéro n'y serait pas
lisible — une place dans un long sous-sol — : il s'ouvre alors plus près, « Tout voir » le rend entier. Son or
bat trois fois quand le plan arrive sous les yeux, puis reste fixe ; il ne bat pas pour qui
réduit les animations. Les autres lots sont gris et **muets** : ni numéro, ni nature, ni porte.
Un local technique n'y est ni nommé, ni distingué d'une autre partie commune ; les signes, eux,
s'y montrent : un extincteur, des bacs de tri ou la sortie servent à tous (#3999).

- **Mes lots** : ceux qu'un lien actif rattache au compte, et ceux qu'il loue par un bail en
  cours. Un locataire voit donc l'étage du lot qu'il loue.
- **Le masquage se fait dans l'API** (`utils/plan/mes_niveaux.py`, `GET /plan/mes-niveaux`),
  jamais à l'écran : la réponse se lit dans le navigateur. La route ne reçoit aucun
  identifiant.
- Un niveau qui n'est pas dessiné n'affiche rien.

### Les lots d'une personne, sur sa fiche (#4005)

Espace CS › Fiches : sous le tableau de « Lots et liens », la fiche d'une personne, inscrite ou sans
compte, montre le plan de chaque niveau dessiné où elle a un lot, ses lots en or, le bâtiment et
l'étage en gras au-dessus — le cadre de « Mes lots » (`NiveauSitue`). Deux lots du même niveau sont
sur le même dessin. Il s'ouvre sur le bâtiment entier, jamais de plus près : c'est le bâtiment qui
sert de repère (« à minima du bâtiment, qu'on se repère »).

- **Le plan du conseil** : les voisins y portent leur numéro, et mènent à leur fiche. L'écran lit
  `GET /plan/niveaux`, puis les seuls niveaux concernés ; la garde est celle des fiches.
- Un lot que personne n'a dessiné est nommé, juste sous le tableau, avec un lien vers la coupe
  (règle 6).
- **La fiche d'un lot** montre le même plan, sous « Le bien » (#4022).
- **Le PDF de « Ma fiche » porte les plans** (24/12/2026, #4026 : « dans la partie lot, il manque les
  plans des lots ») : ceux de « Mes lots », voisins muets, tracés en SVG par `utils/plan/impression`
  des mêmes données servies. Divergence déclarée : ni signes, ni échelle sur le papier.
- **L'export PDF d'une fiche du conseil ne les porte pas** : divergence déclarée, tant que la
  question 3 du §7 est ouverte.

## 7. Les questions ouvertes

1. ~~Qui d'autre voit le plan ?~~ **Tranché le 23/12/2026** : chacun voit l'étage de ses
   propres lots, voisins muets (§6, #3990). Le plan entier reste au conseil.
2. **Les apps natives** reprennent la vue Plan après le site.
3. **L'export** du plan en PDF, par exemple pour un affichage de hall, ou dans l'export d'une fiche
   du conseil : à décider, avec la même règle 3. Celui de « Ma fiche » est tranché (§6, #4026).

4. ~~Les choix du découpage par les tantièmes ?~~ **Retenus tels quels le 26/12/2026** (#3932) : un
   lot sans tantièmes reçoit la surface moyenne des autres et le dit ; un étage qu'aucune clé ne
   couvre se partage en surfaces égales, sans écart annoncé ; un lot dessiné sur plusieurs
   étages y répartit ses tantièmes à parts égales.

## 8. Les lots

| Étape | Ce qu'elle livre | Ticket |
|---|---|---|
| 1 | le modèle, le repère, « Situer la résidence » (adresse → parcelle → bâtiments) et l'affichage des contours | #3930 |
| 2 | l'éditeur de zones (`EditeurNiveau`), la lecture d'un niveau par l'API (`utils/plan/niveaux.py`), la vue Plan et les contrôles de cohérence (`utils/plan/controles.py`) ; la résidence de référence est la première saisie, par l'éditeur | #3931 |
| 3 | l'aide à la saisie : le découpage par les tantièmes (livré) ; la lecture d'une photo est abandonnée (26/12/2026) | #3932 |
| 3 bis | « Où se trouve mon lot », dans « Mes lots & accès » | #3990 |
| 3 ter | le nom des locaux techniques, les bacs de tri, le matériel incendie et la sortie du parking | #3999 |
| 3 ter | les plans des lots d'une personne, sur sa fiche | #4005 |
| 3 quater | les photos des sous-sols et de leurs places, depuis la vue Coupe | #3856 |
| 4 | la vue Plan dans les apps | coprofirst-ios#747, coprofirst-android#660 |

/**
 * Le domaine « admin » du catalogue anglais (#3301) : l’administration : imports, lots, périmètres, copropriété, conservation des affaires. La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN: Record<string, string> = {
	', le {date}': ', on {date}',
	'Accès fixes': 'Fixed access',
	Actualiser: 'Refresh',
	'Admin — Identité': 'Admin — Identity',
	'Administration › Services': 'Administration › Services',
	'adresse e-mail': 'email address',
	'{nombre} dossier sur {total} pourrait changer de catégorie.':
		'{nombre} case out of {total} could change category.',
	'{nombre} dossiers sur {total} pourraient changer de catégorie.':
		'{nombre} cases out of {total} could change category.',
	'Affichée sous le sélecteur, au moment où l’on choisit ce périmètre.':
		'Shown under the selector, when this scope is being chosen.',
	'Affichée sur la pastille du sélecteur, devant le libellé.':
		'Shown on the selector chip, before the label.',
	'Ajouter un sous-périmètre': 'Add a sub-scope',
	'Application refusée': 'Application refused',
	'Application…': 'Applying…',
	'Appliquer au patrimoine': 'Apply to the property records',
	'Appliqué le {date}. Importez un nouveau fichier pour le remplacer.':
		'Applied on {date}. Import a new file to replace it.',
	'Appliquée chaque nuit : un dossier échu perd ses pièces jointes, archivées puis copiées sur le PC par la sauvegarde hors site, et ses auteurs.':
		'Applied every night: an expired case loses its attachments, archived then copied to the PC by the off-site backup, and its authors.',
	'Appt.': 'Flat',
	Archive: 'Archive',
	'Archives produites': 'Archives produced',
	'Association supprimée': 'Association deleted',
	Assurance: 'Insurance',
	"Aucun contrôle ne bloque. {n} point(s) à savoir resteront à compléter après l'application.":
		'No check is blocking. {n} point(s) to note will remain to be completed after applying.',
	'Aucun export dans le volume des sauvegardes.': 'No export in the backup volume.',
	'Aucun import': 'No import',
	'Aucun libellé, code ni description ne contient tous ces mots.':
		'No label, code or description contains all these words.',
	'Aucun lot pour cette recherche.': 'No unit for this search.',
	'Aucun périmètre': 'No scope',
	'Aucun périmètre : recalculer les périmètres.': 'No scope: recalculate the scopes.',
	'Aucun périmètre ne correspond': 'No scope matches',
	'Aucun état descriptif': 'No schedule of units',
	'Aucun dossier clos n’a encore d’échéance.': 'No closed case has a deadline yet.',
	'Aucune association trouvée.': 'No association found.',
	'Aucune catégorie à revoir': 'No category to review',
	'Aucune ligne pour cette recherche.': 'No row for this search.',
	'Audit associations lots': 'Unit associations audit',
	'Aujourd’hui': 'Today',
	'Auto-match': 'Automatic matching',
	'Auto-résoudre copropriétaires': 'Auto-resolve co-owners',
	Bailleur: 'Landlord',
	'BATIMENT | APPARTEMENT | NOM DU COPROPRIÉTAIRE | NOM LOCATAIRE | N° CLÉS':
		'BLOCK | FLAT | CO-OWNER NAME | TENANT NAME | KEY NO.',
	'Baux sans compte locataire rattaché': 'Leases without a linked tenant account',
	Bloquants: 'Blocking',
	'Bât.': 'Block',
	'Bât. {batiment} n°{numero}': 'Block {batiment} no. {numero}',
	'Bâtiment 3, toit, parking…': 'Block 3, roof, car park…',
	"c'est de là que partent les courriels au cabinet.":
		'that is where emails to the firm are sent from.',
	Cabinet: 'Firm',
	'Catégories de dossiers à revoir': 'Case categories to review',
	'Ce périmètre porte lui-même la portée globale : visible de tous les résidents':
		'This scope itself carries the global reach: visible to all residents',
	'Ce périmètre s’ouvre avec tout accès du type coché, sans dépendre d’aucun lot':
		'This scope opens with any access of the ticked type, without depending on any unit',
	'Ce qui ne tombe pas juste dans le patrimoine : un lot sans propriétaire, une place sans circulation, une clé de charges dont la somme diffère de son dénominateur…':
		'What does not add up in the property records: a unit without an owner, a space without an access route, a key for service charges whose total differs from its denominator…',
	'Ce relevé ne modifie rien : il propose. La correction se fait dossier par dossier, depuis sa fiche.':
		'This report changes nothing: it suggests. Corrections are made case by case, from its record.',
	'Celui que représente la copie : ses résidents liront ce qui la cible.':
		'The one the copy represents: its residents will read what targets it.',
	'Chaque copie garde le nom « {libelle} », ses caractéristiques et ses accès fixes ; son code est dérivé du périmètre choisi, et elle se range à la même place qu’ici, après le même voisin. Sous un bâtiment, elle en hérite : ses résidents liront ce qui la cible.':
		'Each copy keeps the name “{libelle}”, its features and its fixed access; its code is derived from the chosen scope, and it is placed in the same position as here, after the same neighbour. Under a block, it inherits from it: its residents will read what targets it.',
	'Choisir le lot': 'Choose the unit',
	'Cité par des contenus publiés': 'Referred to by published content',
	'Clos en': 'Closed in',
	'Clés de charges': 'Keys for service charges',
	'Colonnes attendues : {colonnes}': 'Expected columns: {colonnes}',
	Compagnie: 'Company',
	'Compte trouvé': 'Account found',
	'Confiance haute': 'High confidence',
	'Conservation des dossiers': 'Case retention',
	'Constat seul : rien n’est archivé ni retiré tant que « {tache} » n’est pas activée dans {services}.':
		'Report only: nothing is archived or removed until “{tache}” is enabled in {services}.',
	Constats: 'Findings',
	contrat: 'contract',
	Contrôles: 'Checks',
	'Copie de {libelle} et de ses {n} sous-périmètre(s)':
		'Copy of {libelle} and its {n} sub-scope(s)',
	'Copie posée': 'Copy created',
	'Copier sous d’autres périmètres': 'Copy under other scopes',
	'Copier {libelle}': 'Copy {libelle}',
	'Copier {libelle} et ses {n} sous-périmètre(s)': 'Copy {libelle} and its {n} sub-scope(s)',
	'Copiée le {date}': 'Copied on {date}',
	'Copro lié': 'Co-owner linked',
	'copropriétaire et son n°, bâtiment, lot, type, étage, statut et comptes rattachés':
		'co-owner and their no., block, unit, type, floor, status and linked accounts',
	'Copropriétaire | Locataire | Télécommandes': 'Co-owner | Tenant | Remote controls',
	'Correspondance enregistrée': 'Mapping saved',
	'Courriel direct': 'Direct email',
	'Créer/confirmer le lot et créer le lien copropriétaire ?':
		'Create/confirm the unit and create the co-owner link?',
	'Créez-en un : tant que l’arborescence est vide, un contenu sans périmètre reste visible de tous.':
		'Create one: as long as the tree is empty, content without a scope remains visible to everyone.',
	'Créé dans la fiche de la copropriété avec les caractéristiques de « {libelle} » (étages, appartements…), sans aucun lot. Ses résidents liront ce qui cible la copie.':
		'Created in the co-owned building’s record with the features of “{libelle}” (floors, flats…), without any unit. Its residents will read what targets the copy.',
	'Dernier export illisible : {erreur}': 'Last export unreadable: {erreur}',
	'Dernier export : {archive}': 'Last export: {archive}',
	'Descendre d’un niveau, sous le périmètre au-dessus': 'Move down a level, under the scope above',
	Desserte: 'Access route',
	Direct: 'Direct',
	'divisé de {origine}': 'split from {origine}',
	'dont {n} résolue(s) sans lot, reprise(s)': 'including {n} resolved without a unit, taken back',
	'Duplication impossible': 'Duplication failed',
	'Dupliquer avec ses sous-périmètres': 'Duplicate with its sub-scopes',
	'Décochez pour un regroupement, ou pour retirer un périmètre des formulaires sans toucher aux contenus qui le citent déjà.':
		'Untick for a grouping, or to remove a scope from forms without touching the content that already refers to it.',
	déjà: 'already',
	'Déplacement impossible': 'Move failed',
	dérivé: 'derived',
	désactivé: 'disabled',
	Détail: 'Detail',
	"elle ne se déduit jamais de l'ordre.": 'it is never inferred from the order.',
	'Employé sur les pastilles étroites du calendrier.': 'Used on the narrow chips of the calendar.',
	'En attente de la sauvegarde hors site': 'Awaiting the off-site backup',
	'Erreur chargement': 'Loading error',
	'Erreur import': 'Import error',
	'Erreur lors de la sauvegarde': 'Error while saving',
	'Erreur résolution': 'Resolution error',
	'Erreur suppression': 'Deletion error',
	'Erreur suppression en masse': 'Bulk deletion error',
	'Erreur à la création': 'Error while creating',
	'Erreur à l’enregistrement': 'Error while saving',
	'Espace privatif': 'Private space',
	'et il échoue sans rien dire. Ce relevé est là pour le voir.':
		'and it fails silently. This report is here to show it.',
	'Export lancé : {archive}. Il s’écrit en arrière-plan.':
		'Export started: {archive}. It is being written in the background.',
	'Export vérifié': 'Verified export',
	Exporter: 'Export',
	'Fiche de la copropriété': 'Co-owned building record',
	'Fiche enregistrée': 'Record saved',
	'Hérité d’un périmètre parent — la case de ce nœud est décochée, et c’est normal':
		'Inherited from a parent scope — this node’s box is unticked, and that is normal',
	Icône: 'Icon',
	'ID_BATIMENT | N° LOT | TYPE | ÉTAGE | N° PORTE | N° COPROPRIÉTAIRE | NOM COPROPRIÉTAIRE':
		'BLOCK_ID | UNIT NO. | TYPE | FLOOR | DOOR NO. | CO-OWNER NO. | CO-OWNER NAME',
	'Ignorer cet import': 'Ignore this import',
	'Ignorer cet import ?': 'Ignore this import?',
	'Ignorer cette ligne': 'Ignore this row',
	'Ignorer cette ligne ?': 'Ignore this row?',
	Ignorés: 'Ignored',
	'Il manque {ecart} sur {denominateur}': '{ecart} missing out of {denominateur}',
	'Import : {importes} ajoutés, {doublons} doublons, {ignores} ignorés':
		'Import: {importes} added, {doublons} duplicates, {ignores} ignored',
	'Import ignoré': 'Import ignored',
	'Import Lots': 'Units import',
	'Import refusé': 'Import refused',
	'Import Télécommandes': 'Remote controls import',
	'Import Vigik': 'Vigik import',
	Importer: 'Import',
	'Importer un fichier Excel': 'Import an Excel file',
	'Importez un fichier .xlsx pour démarrer.': 'Import an .xlsx file to start.',
	'Import…': 'Importing…',
	'Impossible de lire les lots': 'Unable to read the units',
	'Impossible d’afficher la fiche': 'Unable to display the record',
	'Impossible d’afficher les baux': 'Unable to display the leases',
	'Impossible d’afficher les lots': 'Unable to display the units',
	'Impossible d’afficher l’arborescence': 'Unable to display the tree',
	'Impossible d’analyser les dossiers': 'Unable to analyse the cases',
	'Indices du fichier': 'Clues from the file',
	'Indices du fichier : {proprietaire}': 'Clues from the file: {proprietaire}',
	Interlocuteur: 'Contact person',
	'Jamais vérifiée depuis cet écran.': 'Never checked from this screen.',
	"l'AFUL, une voie communale. Ce qui couvre « toute la copropriété » ne le couvre alors pas : un contrat d'entretien de la résidence n'apparaîtra pas dans son filtre. Sans effet sur qui le voit.":
		'the AFUL, a public road. What covers “the whole co-owned building” then does not cover it: a maintenance contract of the residence will not appear in its filter. No effect on who sees it.',
	"L'assistant lit le règlement": 'The assistant is reading the co-ownership rules',
	"L'assistant lit le règlement versé dans Ma résidence et en tire le tableau des lots, comme un fichier importé. La lecture prend plusieurs minutes et remplace ce qui attend ; rien ne touche au patrimoine avant « Appliquer ».":
		'The assistant reads the co-ownership rules filed in My residence and draws up the table of units from them, like an imported file. Reading takes several minutes and replaces what is pending; nothing touches the property records before “Apply”.',
	"L'association de « {nom} » avec {lot} ({batiment}).":
		'The association of “{nom}” with {lot} ({batiment}).',
	"L'assurance est un {contrat} : elle se modifie dans {lien}, avec son prestataire, son échéance et son attestation.":
		'Insurance is a {contrat}: it is edited in {lien}, with its contractor, its expiry date and its certificate.',
	'La base ne se restaure pas.': 'The database does not restore.',
	'La base se restaure à l’identique.': 'The database restores identically.',
	'la case ci-dessus est décochée, et c’est normal. La cocher n’ajouterait rien ; la laisser décochée ne retire rien. Pour changer cela, il faut décocher la case du périmètre parent.':
		'the box above is unticked, and that is normal. Ticking it would add nothing; leaving it unticked removes nothing. To change this, untick the box of the parent scope.',
	'La lecture du règlement a échoué': 'Reading the co-ownership rules failed',
	'La politique de confidentialité annonce ces durées.': 'The privacy policy states these periods.',
	'La politique de confidentialité n’annonce pas ces durées : son texte a été modifié. Ajoutez la phrase à la rubrique « Durée de conservation » avant la première échéance.':
		'The privacy policy does not state these periods: its text has been changed. Add the sentence to the “Retention period” section before the first deadline.',
	'La somme tombe juste': 'The total adds up',
	'la télécommande': 'the remote control',
	'La vérification n’a pas pu s’exécuter : {erreur}': 'The check could not run: {erreur}',
	'Laissé vide, il vaudra {code}. Il ne pourra plus être modifié : c’est lui qui sera enregistré dans les contenus.':
		'If left empty, it will be {code}. It cannot be changed afterwards: it is what will be stored in the content.',
	'Lancement…': 'Starting…',
	'Lancer la lecture': 'Start reading',
	'le badge Vigik': 'the Vigik access fob',
	'Le cabinet et son mandat se modifient dans {lien}.':
		'The firm and its mandate are edited in {lien}.',
	'Ses {membres}, eux, vivent dans {annuaire}': 'Its {membres}, for their part, live in {annuaire}',
	'Le fichier cite : {lettres}.': 'The file cites: {lettres}.',
	'le libellé, le code, la description': 'the label, the code, the description',
	'Le numéro de la copropriété chez son syndic. Il préfixe les sujets des courriels qui lui sont envoyés.':
		"The co-owned building's number at its managing agent. It prefixes the subjects of emails sent to it.",
	'Le périmètre « {libelle} »': 'The scope “{libelle}”',
	'Le périmètre « {libelle} » et ses {n} sous-périmètre(s), qui seront supprimés avec lui.':
		'The scope “{libelle}” and its {n} sub-scope(s), which will be deleted with it.',
	'Le rattachement se fait automatiquement sur l’{adresse} du bail. Il échoue quand le locataire s’inscrit avec une autre adresse, ou quand le bail est créé après son inscription':
		'Linking is done automatically on the {adresse} of the lease. It fails when the tenant signs up with another address, or when the lease is created after they sign up',
	"Le règlement nomme les bâtiments par une lettre ou un numéro qui n'est pas forcément celui de l'application. La correspondance se saisit ici":
		'The co-ownership rules name the blocks by a letter or number that is not necessarily the one used in the application. The mapping is entered here',
	'Le serveur garde une archive {n} jours après sa copie sur le PC, puis la retire ; le PC les garde toutes.':
		'The server keeps an archive for {n} days after it is copied to the PC, then removes it; the PC keeps them all.',
	"Lecture de l'état descriptif impossible": 'Unable to read the schedule of units',
	'Lecture refusée': 'Reading refused',
	'les en-têtes seuls, une colonne par clé de charges à ajouter sur le modèle de la dernière.':
		'headers only, one column per key for service charges, to add following the last one.',
	'Les {n} dossiers existants sont dans une catégorie cohérente avec leur contenu.':
		'The {n} existing cases are in a category consistent with their content.',
	"Lettre de l'acte": 'Letter in the deed',
	"Lettres de l'acte": 'Letters in the deed',
	'Liaisons mises à jour': 'Links updated',
	'Libellé court': 'Short label',
	Lien: 'Link',
	'Lier : {lot}': 'Link: {lot}',
	'Lier un occupant': 'Link an occupant',
	'Ligne ignorée': 'Row ignored',
	'Ligne mise à jour': 'Row updated',
	'Ligne remise en attente': 'Row put back to pending',
	'Ligne supprimée': 'Row deleted',
	'Lignes lues': 'Rows read',
	'Lignes lues — défiler pour voir toutes les clés': 'Rows read — scroll to see all the keys',
	"Liste toutes les associations utilisateur ↔ lot actives. Permet de repérer et supprimer les affectations erronées (faux positifs de l'auto-match).":
		'Lists all active user ↔ unit associations. Helps spot and delete wrong assignments (false positives from automatic matching).',
	'loc. {nom}': 'ten. {nom}',
	'Locataire a refusé': 'Tenant refused',
	'Locataire du bail': 'Tenant on the lease',
	'locataire {nom}': 'tenant {nom}',
	'Lot confirmé et lien copropriétaire créé': 'Unit confirmed and co-owner link created',
	'Déjà parti de ce lot, donc non rattaché : {noms}. De retour ? Ajoutez-le par le crayon de la ligne.':
		'Already left this unit, so not linked: {noms}. Back again? Add them with the pencil on the row.',
	'non rattaché': 'not linked',
	'Pour le rattacher : crayon, le retirer, puis « Ajouter ».':
		'To link them: pencil, remove them, then “Add”.',
	'Ligne mise à jour. Ce locataire n’est pas rattaché au lot choisi : le badge n’est plus à son nom.':
		'Row updated. This tenant is not linked to the chosen unit: the access fob is no longer in their name.',
	'Déjà parti du lot, donc badge non remis : {noms}. De retour ? Choisissez-le par le crayon de la ligne.':
		'Already left the unit, so access fob not handed over: {noms}. Back again? Choose them with the pencil on the row.',
	'Lot en base': 'Unit in the database',
	'Lot lié': 'Unit linked',
	'Lot reconnu': 'Unit recognised',
	'Lot à préciser': 'Unit to specify',
	"lot, bâtiment, nature, porte ou place, niveau, circulation et lot d'origine":
		'unit, block, type, door or space, level, access route and original unit',
	'Lots lus': 'Units read',
	'L’adresse de l’installation, celle des liens des courriels et des pages légales.':
		'The address of the installation, used in email links and legal pages.',
	'L’arborescence qui sert à localiser une demande': 'The tree used to locate a request',
	'L’assistant lit le règlement…': 'The assistant is reading the co-ownership rules…',
	'l’ensemble du conseil syndical': "the whole co-owners' council",
	'L’exercice est l’année civile.': 'The financial year is the calendar year.',
	'L’exercice suit le mois de début de la fiche copropriété.':
		'The financial year follows the start month in the co-owned building’s record.',
	Mandat: 'Mandate',
	'Mandataire (gestion)': 'Letting agent (management)',
	membres: 'members',
	'Modifier {libelle}': 'Edit {libelle}',
	"N'appartient pas à la copropriété": 'Not part of the co-owned building',
	'Ne se restaure pas : {ecarts}': 'Does not restore: {ecarts}',
	'Niv.': 'Lvl',
	Niveau: 'Level',
	'Nom copropriétaire': 'Co-owner name',
	'Fichier antérieur à la vente': 'File predates the sale',
	"Après une vente, seul l'acheteur est rattaché d'office au lot vendu. Un autre copropriétaire que le fichier nomme se lie par le crayon de la ligne, puis « Valider » si elle n'est pas résolue.":
		'After a sale, only the buyer is linked automatically to the unit sold. Another co-owner named in the file is linked with the pencil on the row, then “Confirm” if it is not resolved.',
	'nom du compte, porte ou place, n° de lot et bâtiment':
		'account name, door or space, unit no. and block',
	'Nom, lot ou bâtiment…': 'Name, unit or block…',
	'Nom, n° de copropriétaire, bâtiment, lot…': 'Name, co-owner no., block, unit…',
	'Non exportées (absentes des modèles) : {tables}.':
		'Not exported (missing from the models): {tables}.',
	'Non lié': 'Not linked',
	'non modifiable : il est enregistré dans les contenus déjà publiés.':
		'cannot be changed: it is stored in content already published.',
	'Non proposé à la saisie': 'Not offered when entering',
	'Note interne…': 'Internal note…',
	'Notes admin': 'Admin notes',
	'Nouveau bâtiment': 'New block',
	'Nouveau périmètre': 'New scope',
	'Nouveau périmètre de premier niveau': 'New top-level scope',
	'Numéro du nouveau bâtiment': 'Number of the new block',
	'N° Copro': 'Co-owner no.',
	'N° de lot, bâtiment, nature, porte ou place…': 'Unit no., block, type, door or space…',
	'n° de lot, nom courant, n° de porte ou de place, et bâtiment':
		'unit no., everyday name, door or space no., and block',
	'N° de lot, nom courant, porte ou place, bâtiment…':
		'Unit no., everyday name, door or space, block…',
	'N° de mandat': 'Mandate no.',
	'N° de police': 'Policy no.',
	'N° Lot': 'Unit no.',
	'Occupant lié': 'Occupant linked',
	'Occupants du lot': 'Occupants of the unit',
	'Occupants liés': 'Linked occupants',
	Ordre: 'Position',
	'ou sur l’un de ses sous-périmètres': 'or at one of its sub-scopes',
	"Pas de tableau ? L'assistant peut lire l'état descriptif dans le règlement versé (Ma résidence › Règlement) et remplir l'atelier à votre place.":
		'No table? The assistant can read the schedule of units in the filed co-ownership rules (My residence › Rules) and fill in the workshop for you.',
	'personne ne s’est inscrit sous ce nom. C’est la situation ordinaire, rien à corriger.':
		'nobody has signed up under this name. This is the usual situation, nothing to correct.',
	'Porte / place': 'Door / space',
	Poser: 'Set',
};

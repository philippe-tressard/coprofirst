/**
 * Le domaine « conseil-materiel » du catalogue anglais (#4362) : les clés, le matériel et les
 * consommables de la copropriété — où ils se rangent, qui les a, les étiquettes. La clé est le libellé français ;
 * les termes de copropriété viennent du glossaire (`GET /glossaire`). Contrôle :
 * `npm run lint:catalogue`.
 */
export const CONSEIL_MATERIEL: Record<string, string> = {
	//  L’onglet et la liste
	'🔑 Matériel & clés': '🔑 Equipment & keys',
	'Où est chaque clé et chaque matériel de la copropriété, qui l’a en main, et ce qu’il reste des consommables : prendre, rendre ou confier en un appui, depuis la liste ou le QR code de l’étiquette.':
		'Where each of the co-owned building’s keys and pieces of equipment is, who has it, and what is left of the consumables: take, return or hand over in one tap, from the list or from the QR code on the label.',
	'Ajouter une clé ou un matériel': 'Add a key or equipment',
	'Aucune clé, aucun matériel': 'No keys, no equipment',
	'Un nom et un rangement suffisent pour commencer ; les étiquettes s’impriment après.':
		'A name and a storage place are enough to start; labels are printed afterwards.',
	'C-04, toit, tondeuse…': 'C-04, roof, mower…',
	'le repère, le nom, le rangement et qui l’a': 'tag, name, storage place and who has it',
	'Impossible d’afficher les clés et le matériel': 'Unable to display keys and equipment',
	'Rien ne correspond': 'Nothing matches',
	'Rien ne correspond hors des Archives': 'Nothing matches outside the Archives',
	'Tout est archivé': 'Everything is archived',
	'🔑 Clés': '🔑 Keys',
	'🧰 Matériel': '🧰 Equipment',
	'💡 Consommable': '💡 Consumable',
	'💡 Consommables': '💡 Consumables',
	CLÉ: 'KEY',
	'MATÉR.': 'EQUIP.',
	'CONSO.': 'CONSUM.',
	'la clé': 'the key',
	'le matériel': 'the item',
	'le consommable': 'the consumable',

	//  L’état
	'À sa place': 'In its place',
	'En panne': 'Has a fault',
	Introuvable: 'Missing',
	'En retard': 'Late',
	'En panne ou introuvable': 'Fault or missing',
	'{n} sur {total} à sa place': '{n} of {total} in place',
	'{n} en stock': '{n} in stock',
	'{n} exemplaire perdu': '{n} item lost',
	'{n} exemplaires perdus': '{n} items lost',

	//  Les gestes
	'Je prends': 'I’m taking it',
	'Je rends': 'I’m returning it',
	'Je le prends': 'I’m taking it over',
	'Confier à…': 'Hand over to…',
	'Autre date': 'Another date',
	perdu: 'lost',
	Vu: 'Seen',
	Retrouvé: 'Found',
	Réparé: 'Repaired',
	'Ouvrir un dossier': 'Open a case',
	'Déclarer perdu': 'Report as lost',
	'{nom} a perdu {repere} ? L’exemplaire ne compte plus parmi ceux qui restent.':
		'Has {nom} lost {repere}? It no longer counts among those left.',
	'Un exemplaire de {repere} n’est plus à sa place ? Il ne compte plus parmi ceux qui restent.':
		'Is one {repere} no longer in its place? It no longer counts among those left.',
	'{repere} : retour attendu le {date}': '{repere}: due back on {date}',
	'{repere} : garde permanente': '{repere}: permanent custody',
	'{repere} : un exemplaire perdu': '{repere}: one item lost',
	'{repere} : vu aujourd’hui': '{repere}: seen today',
	'{repere} est rendu : {rangement}': '{repere} is returned: {rangement}',
	'{repere} est confié': '{repere} is handed over',
	'{repere} est retrouvé': '{repere} has been found',
	'{repere} est noté en panne': '{repere}: fault recorded',
	'{repere} fonctionne de nouveau': '{repere} is working again',

	//  Le stock d’un consommable
	'J’en prends': 'I’m taking one',
	Réapprovisionner: 'Restock',
	'Combien en ajouter': 'How many to add',
	'{n} au plus : un stock ne dépasse pas {max} pièces.':
		'{n} at most: a stock cannot go above {max} items.',
	'{repere} : il en reste {n}': '{repere}: {n} left',
	'{repere} : le stock est épuisé': '{repere}: out of stock',
	'{repere} : {n} en stock': '{repere}: {n} in stock',

	//  Qui l’a
	Vous: 'You',
	'👤 Vous l’avez depuis le {date}': '👤 You have had it since {date}',
	'👤 {nom}, depuis le {date}': '👤 {nom}, since {date}',
	'retour attendu le {date}': 'due back on {date}',
	'garde permanente': 'permanent custody',
	'noté par {auteur}': 'recorded by {auteur}',
	'retour enregistré par {auteur}': 'return recorded by {auteur}',
	'Vu le {date} par {nom}': 'Seen on {date} by {nom}',
	'Vu le {date}': 'Seen on {date}',
	'Ajouté le {date}': 'Added on {date}',
	'dernière personne : {nom}, {date}': 'last person: {nom}, {date}',
	'Qui l’a eu': 'Who has had it',
	'Personne ne l’a encore rendu': 'Nobody has returned it yet',

	//  Confier, et la date du retour
	'{repere} passe de {nom} à quelqu’un d’autre.': '{repere} goes from {nom} to someone else.',
	'Un exemplaire de {repere} quitte sa place.': 'One {repere} leaves its place.',
	'Impossible d’afficher les listes': 'Unable to display the lists',
	'À qui': 'To whom',
	'Un compte du site': 'A site account',
	'Une autre personne': 'Someone else',
	'— choisir une personne —': '— choose a person —',
	'La personne est prévenue dans l’application, sans détail sur ce qui est confié.':
		'The person is notified in the app, with no details of what is handed over.',
	'Lu par le conseil syndical et l’administration seulement. Le téléphone et le courriel s’effacent au retour ; le nom, 12 mois après, ou 3 ans pour la dernière personne à l’avoir eu.':
		'Read by the co-owners’ council and the site administrator only. The phone number and email are erased on return; the name, 12 months later, or 3 years for the last person to have had it.',
	'Retour attendu le': 'Due back on',
	'Garde permanente': 'Permanent custody',
	'Aucune date, aucun rappel : il reste en main tant que personne ne le rend.':
		'No date, no reminder: it stays with them until it is returned.',
	'Passé ce jour, un rappel part : à la personne si elle a un compte, sinon à qui l’a confié.':
		'After that day, a reminder goes out: to the person if they have an account, otherwise to whoever handed it over.',

	//  La fiche
	'Corriger la fiche': 'Correct the record',
	'Toit du bâtiment 2, local technique…': 'Roof of block 2, plant room…',
	'Tondeuse, échelle…': 'Mower, ladder…',
	'Ampoule E27, pile AA…': 'E27 bulb, AA battery…',
	'Ce qu’il en reste, à la pièce.': 'How many are left, counted one by one.',
	'Recomptez d’abord : ce total remplace le stock. Pour en ajouter, prenez « Réapprovisionner ».':
		'Count again first: this total replaces the stock. To add some, use “Restock”.',
	Rangement: 'Storage',
	'Lieu exact': 'Exact place',
	'Boîte à clés du local vélos, crochet 4': 'Key box in the bike room, hook 4',
	'Les exemplaires identiques, sous un seul repère.': 'Identical items, under a single tag.',
	'Repère sur l’étiquette': 'Tag on the label',
	'Vide, le numéro suivant de la série.': 'Leave empty for the next number in the series.',
	'Le changer oblige à réimprimer l’étiquette.': 'Changing it means printing the label again.',
	'Ce qu’elle ouvre': 'What it opens',
	//  « Note » seul est la note d’un avis, « Rating » (#4379).
	'Note|fiche': 'Note',
	'Photographiez le trousseau ou le matériel, jamais le profil d’une clé ni son numéro de fabricant : ils suffisent à la refaire.':
		'Photograph the bunch of keys or the equipment, never the profile of a key or its manufacturer number: they are enough to copy it.',
	'Fiche ajoutée': 'Record added',
	'Fiche supprimée': 'Record deleted',
	'Cette fiche n’existe plus.': 'This record no longer exists.',
	'{repere} est aux Archives, en bas de la liste.':
		'{repere} is in the Archives, at the bottom of the list.',
	'Restaurer — la fiche revient dans la liste': 'Restore — the record returns to the list',
	'Supprimer la fiche': 'Delete the record',
	'Supprimer — avec son historique et ses photos': 'Delete — with its history and photos',
	'{repere}, son historique et ses photos': '{repere}, its history and its photos',

	//  Les étiquettes
	'Imprimer son étiquette (PDF)': 'Print its label (PDF)',
	'Toutes les étiquettes (PDF)': 'All labels (PDF)',
	'Étiquettes des clés (PDF)': 'Key labels (PDF)',
	'Étiquettes du matériel (PDF)': 'Equipment labels (PDF)',
	'Étiquettes des consommables (PDF)': 'Consumable labels (PDF)',
};

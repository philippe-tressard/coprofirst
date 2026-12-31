/**
 * Le domaine « affaires » du catalogue anglais, suite (#3300) : la fin des écrans
 * d'affaires, les pages Affaires et Tableau de bord, et les libellés lus dans les tables
 * (catégories, états, colonnes du kanban). Découpé d'`affaires.ts` sous le plafond de
 * 500 lignes. Contrôle : `npm run lint:catalogue`.
 */
export const AFFAIRES_2: Record<string, string> = {
	'Nom du contact': 'Contact name',
	'Nouveau prestataire': 'New contractor',
	'Activer le suivi': 'Turn on follow-up',
	'Seul le conseil syndical suit une actualité.':
		"Only the co-owners' council follows up a news item.",
	'Seul le conseil syndical fait avancer le suivi d’un dossier.':
		"Only the co-owners' council moves the follow-up of a case forward.",
	'Votre demande part en « Ouvert ». Le conseil syndical fait ensuite avancer son suivi.':
		"Your request starts as “Open”. The co-owners' council then moves its follow-up forward.",
	'Suivre ce dossier au {kanban}': 'Follow this case on the {kanban}',
	kanban: 'kanban',
	'Coché d’office pour « Étude & travaux ». La carte se range d’après le statut ci-dessus :':
		'Ticked by default for “Study & works”. The card is placed according to the status above:',
	CS: "Co-owners' council",
	Terminé: 'Done',
	'Proposition de l’assistant : à appliquer ou annuler': 'Assistant’s proposal: apply or cancel',
	'Proposition appliquée': 'Proposal applied',
	'Synthèse enregistrée': 'Summary saved',
	'Synthèse supprimée': 'Summary deleted',
	'Synthèse validée': 'Summary approved',
	'Validée le {date} par {nom}': 'Approved on {date} by {nom}',
	'Modifier la synthèse': 'Edit the summary',
	'Supprimer la synthèse': 'Delete the summary',
	'Ce texte a été produit par une intelligence artificielle et peut comporter des imprécisions : seul le fil du dossier fait foi.':
		'This text was produced by artificial intelligence and may contain inaccuracies: only the case thread is authoritative.',
	'Synthèse à rédiger': 'Summary to be written',
	"l'assistant n'a rien rédigé": 'the assistant wrote nothing',
	'Brouillon visible du conseil syndical seulement.':
		"Draft visible to the co-owners' council only.",
	Brouillon: 'Draft',
	Difficultés: 'Difficulties',
	'Amélioration suggérée': 'Suggested improvement',
	"Ce qui s'est passé": 'What happened',
	'Les chiffres': 'The figures',
	'durée, étapes, suites et relances': 'duration, stages, follow-ups and reminders',
	'La frise': 'The timeline',
	'jours ouvrés passés à chaque étape': 'working days spent at each stage',
	'Face à la moyenne': 'Against the average',
	"les dossiers de même catégorie sur l'exercice":
		'cases of the same category over the financial year',
	'Le rythme': 'The pace',
	'suites par semaine, semaines muettes': 'follow-ups per week, silent weeks',
	'La récidive et la chronologie': 'Recurrence and chronology',
	'La chronologie': 'Chronology',
	'La récidive': 'Recurrence',
	'le même équipement, déjà réparé': 'the same equipment, already repaired',
	'états datés, relances et réouverture': 'dated statuses, reminders and reopening',
	'Les difficultés': 'Difficulties',
	'ce qui a ralenti le dossier': 'what slowed the case down',
	"L'amélioration suggérée": 'Suggested improvement',
	'pour le prochain dossier': 'for the next case',
	"Proposition de l'assistant": 'Assistant’s proposal',
	'à appliquer ou annuler': 'apply or cancel',
	Relancer: 'Rerun',
	'Relancer|syndic': 'Send a reminder',
	Recommencer: 'Start again',
	'Rédigez la synthèse avant de la valider': 'Write the summary before approving it',
	Urgence: 'Urgent',
	'{n} dossier suivi': '{n} case followed',
	'{n} dossiers suivis': '{n} cases followed',
	'Hors fusion :': 'Left out of the merge:',
	"Aucun autre dossier à fusionner pour l'instant : choisissez une conciliation.":
		'No other case to merge for now: choose a reconciliation.',
	'Proposition impossible': 'Proposal not possible',
	'Impossible de vérifier qui lirait ces dossiers': 'Unable to check who would read these cases',
	'{n} dossiers fusionnés dans {numero}': '{n} cases merged into {numero}',
	'Fusion impossible': 'Merge not possible',
	'Vérification de qui lirait ces dossiers…': 'Checking who would read these cases…',
	'{numero} absorbe {autres} : leurs suites, pièces jointes et courriels le rejoignent, et il reste ouvert.':
		'{numero} absorbs {autres}: their follow-ups, attachments and emails join it, and it stays open.',
	'{numero}, le plus ancien, absorbe {autres} : leurs suites, pièces jointes et courriels le rejoignent, et il reste ouvert.':
		'{numero}, the oldest, absorbs {autres}: their follow-ups, attachments and emails join it, and it stays open.',
	'Une fusion ne se défait pas.': 'A merge cannot be undone.',
	'L’assistant propose un titre et une description…':
		'The assistant is proposing a title and a description…',
	'Titre du dossier fusionné': 'Title of the merged case',
	'Nouvelle proposition': 'New proposal',
	'Contenu de l’actualité…': 'News item content…',
	'Décrivez le problème avec le maximum de détails (localisation, depuis quand, fréquence…)':
		'Describe the problem in as much detail as possible (location, since when, how often…)',
	'Le groupe est commun à toute la copropriété : le message portera le titre et le périmètre, avec un lien vers l’application — jamais le contenu.':
		'The group is shared by the whole co-owned building: the message will carry the title and the scope, with a link to the app — never the content.',
	'Le message est publié sur le groupe WhatsApp ; les photos jointes partent avec.':
		'The message is posted to the WhatsApp group; attached photos go with it.',
	'Titre et description sont obligatoires.': 'Title and description are required.',
	'Choisissez une catégorie : c’est elle qui décide de qui traite.':
		'Choose a category: it decides who handles it.',
	'Veuillez saisir le nom de la personne.': 'Please enter the person’s name.',
	'l’intervenant': 'the contractor assigned',
	'la récurrence': 'the recurrence',
	'le suivi de l’actualité': 'the news item’s follow-up',
	'l’état de suivi': 'the follow-up status',
	'l’inscription au kanban': 'the kanban entry',
	'Ce changement de catégorie efface {pertes}.': 'This category change erases {pertes}.',
	'Qui le lit change : {lecture}. Cela vaut pour tout le dossier et tout son fil, suites déjà écrites comprises.':
		'Who reads it changes: {lecture}. This applies to the whole case and its whole thread, including follow-ups already written.',
	'Changer qui la lit': 'Change who reads it',
	'Changer qui le lit': 'Change who reads it',
	'Qui la lit : {titre}. {phrase}': 'Who reads it: {titre}. {phrase}',
	'Qui le lit : {titre}. {phrase}': 'Who reads it: {titre}. {phrase}',
	'En faire une actualité': 'Make it a news item',
	'En faire un dossier suivi': 'Make it a tracked case',
	'Aucun dossier lié ne peut être fusionné avec celui-ci.':
		'No linked case can be merged with this one.',
	'Le réglage de la saisie n’a pas pu être enregistré': 'The entry setting could not be saved',
	'Le motif sera transmis au conseil syndical, avec le contenu concerné.':
		"The reason will be passed on to the co-owners' council, with the content concerned.",
	'Pourquoi signalez-vous ce contenu ?': 'Why are you reporting this content?',
	'Propos déplacés, information fausse, publication en double…':
		'Inappropriate remarks, false information, duplicate post…',
	Signaler: 'Report an issue',
	'Signalement transmis au conseil syndical': "Issue passed on to the co-owners' council",
	'Erreur chargement du flux': 'Error loading the feed',
	'Erreur chargement : {erreur}': 'Loading error: {erreur}',
	'Retrait impossible': 'Removal not possible',
	'Impossible de charger le flux': 'Unable to load the feed',
	'Vérifiez votre connexion et réessayez.': 'Check your connection and try again.',
	Épinglé: 'Pinned',
	'Rien de récent qui vous concerne': 'Nothing recent that concerns you',
	'Aucune activité récente': 'No recent activity',
	'Fermer la recherche': 'Close search',
	Rechercher: 'Search',
	'dossiers et leurs suites, actualités, annonces, archives':
		'cases and their updates, news, ads, archives',
	'{n} élément trouvé': '{n} item found',
	'{n} éléments trouvés': '{n} items found',
	'Rien pour « {terme} »': 'Nothing for “{terme}”',
	'Essayez un autre mot, ou un mot de moins.': 'Try another word, or one word fewer.',
	'Les mouvements de la résidence apparaîtront ici.': 'Activity in the residence will appear here.',
	"Impossible d'afficher les demandes": 'Unable to display the requests',
	'Aucun dossier trouvé': 'No case found',
	'Aucune demande': 'No requests',
	'Essayez un autre mot, ou incluez les Archives.': 'Try another word, or include the Archives.',
	'Signalez un problème ou posez une question au conseil syndical.':
		"Report an issue or ask the co-owners' council a question.",
	"Impossible d'afficher les archives": 'Unable to display the archives',
	'Aucune archive': 'No archives',
	'Les dossiers clos et les actualités passées rejoignent cet onglet.':
		'Closed cases and past news items move to this tab.',
	'{objet} introuvable': '{objet} not found',
	'Dossier illisible pour le moment — réessayez dans un instant.':
		'Case cannot be read at the moment — try again shortly.',
	'Impossible d’afficher ce dossier': 'Unable to display this case',
	'Relancer la synthèse': 'Rerun the summary',
	"L'assistant propose une nouvelle rédaction, que vous appliquerez ou annulerez. Votre consigne s'ajoute au prompt de l'usage ; appliquée, elle est gardée pour la prochaine relance.":
		'The assistant proposes a new draft, which you will apply or cancel. Your instruction is added to the prompt for this use; once applied, it is kept for the next rerun.',
	'Consigne complémentaire': 'Additional instruction',
	'Plus court, insister sur les relances restées sans réponse…':
		'Shorter, stress the reminders left unanswered…',
	'Recommencer la synthèse': 'Start the summary again',
	"L'assistant propose une nouvelle rédaction, sans consigne complémentaire — appliquée, celle-ci est effacée. Les rédactions précédentes restent dans l'historique.":
		'The assistant proposes a new draft, without an additional instruction — once applied, that instruction is cleared. Earlier drafts remain in the history.',
	"La synthèse et son entrée de l'historique sont retirées, y compris du carnet d'entretien. Vous pourrez en produire une nouvelle.":
		'The summary and its history entry are removed, including from the maintenance log. You can produce a new one.',
	'Valider la synthèse': 'Approve the summary',
	"Validée, la synthèse est lue par tous ceux qui lisent le dossier, et versée au carnet d'entretien. Le conseil peut encore la corriger ou la supprimer.":
		"Once approved, the summary is read by everyone who reads the case, and added to the maintenance log. The co-owners' council can still correct or delete it.",
	Essentielle: 'Essential',
	'Les champs qu’il faut, rien de plus': 'The fields you need, nothing more',
	Complète: 'Full',
	'Toutes les sections, pour qualifier et suivre': 'All sections, to qualify and follow up',
	'CS et présents': "Co-owners' council and attendees",
	'Rouvrir la discussion': 'Reopen the discussion',
	'📰 Actualité': '📰 News',
	'📅 Calendrier': '📅 Calendar',
	'🛠️ Dossier': '🛠️ Case',
	'🔵 Ouvert': '🔵 Open',
	'🟣 À l’AG': '🟣 At the general meeting',
	'🟡 Chez le syndic': '🟡 With the managing agent',
	'🟠 Chez le prestataire': '🟠 With the contractor',
	'🟢 Résolu': '🟢 Resolved',
	'⚫ Annulé': '⚫ Cancelled',
	'🟡 En cours': '🟡 In progress',
	'Ce qui me concerne': 'What concerns me',
	'Nouvelle actualité': 'New news item',
	AG: 'General meeting',
	'Aucun dossier': 'No cases',
	'CS (en cours)': "Co-owners' council (in progress)",
	'Syndic (en cours)': 'Managing agent (in progress)',
	'Prestataire (en cours)': 'Contractor (in progress)',
	'⚡ Urgent': '⚡ Urgent',
	'Elle part en « Ouvert », ou dans l’état choisi ci-dessus — « Résolu » si tout est déjà réglé. Une Suite trace ensuite son avancée au fil. Un repère seulement — ni kanban, ni relance. « Annulé » la range aussitôt aux archives, « Résolu » trente jours après.':
		'It starts as “Open”, or in the status chosen above — “Resolved” if everything is already settled. A follow-up then records its progress in the thread. Just a marker — no kanban, no reminder. “Cancelled” files it straight away in the archives, “Resolved” thirty days later.',
	'🛠️ Panne': '🛠️ Fault',
	'Ascenseur, chauffage, éclairage, fuite, porte — à réparer':
		'Lift, heating, lighting, leak, door — to be repaired',
	'📢 Nuisance & propreté': '📢 Nuisance & cleanliness',
	'Bruit, odeurs, stationnement…': 'Noise, smells, parking…',
	'🔑 Accès & accueil': '🔑 Access & reception',
	'Interphone, boîte aux lettres, emménagement': 'Intercom, letterbox, moving in',
	'🌳 Espaces verts': '🌳 Green spaces',
	'Élagage, haies, arrosage, allées…': 'Pruning, hedges, watering, paths…',
	'💧 Sinistre': '💧 Damage',
	'Dégât constaté : eau, incendie, vandalisme…': 'Damage found: water, fire, vandalism…',
	'🏗️ Étude & travaux': '🏗️ Study & works',
	'Diagnostic, sondage, devis, chantier suivi par le conseil':
		"Property report, poll, quote, works followed by the co-owners' council",
	'🧰 Entretien': '🧰 Maintenance',
	'Visite ou maintenance d’un prestataire, récurrente ou non':
		'Visit or maintenance by a contractor, recurring or not',
	'❓ Question': '❓ Question',
	'Information, procédure…': 'Information, procedure…',
	'🐛 Bug': '🐛 Bug',
	'Pb technique sur le site': 'Technical problem on the site',
	'Information — suivi optionnel': 'Information — optional follow-up',
	'consignée au carnet d’entretien': 'recorded in the maintenance log',
	'Les catégories marquées d’un liseré doré alimentent le carnet d’entretien : un dossier résolu dans l’une d’elles y est consigné, rangé sous l’équipement que le conseil syndical désigne, consultable par tout copropriétaire (décret n° 2001-477).':
		"Categories marked with a gold edge feed the maintenance log: a case resolved in one of them is recorded there, filed under the equipment the co-owners' council designates, and can be consulted by any co-owner (decree no. 2001-477).",
	'Bonne nuit': 'Good night',
	Bonjour: 'Hello',
	'Bon après-midi': 'Good afternoon',
	Bonsoir: 'Good evening',
	"Fil d'activité": 'Activity feed',
	"Fusionner verse les suites des autres dossiers dans {numero} : toute personne qui le lit les lirait. Pour chaque dossier que cela ferait lire à quelqu'un qui ne le lisait pas, décidez comment concilier{tiret}ou laissez-le hors de la fusion.":
		'Merging moves the follow-ups of the other cases into {numero}: anyone who reads it would read them. For each case this would expose to someone who did not read it, decide how to reconcile{tiret}or leave it out of the merge.',
	'{brouillon}, visible du conseil syndical seulement : à relire, puis valider.':
		"{brouillon}, visible to the co-owners' council only: to be reread, then approved.",
	//  Le reclassement d'un dossier Bug proposé par l'éditeur (#3733).
	'Reclasser ce dossier': 'Reclassify this case',
	'Il passera en « {categorie} » et sera lu comme les autres dossiers de cette catégorie, avec tout son fil : {qui}.':
		'It will move to “{categorie}” and be read like the other cases of that category, with its whole thread: {qui}.',
	Reclasser: 'Reclassify',
	'Garder ce dossier privé': 'Keep this case private',
	'Il restera lu du seul gestionnaire du site, et il sera clos. Pour une demande à la copropriété, vous ouvrirez un nouveau dossier.':
		'It will stay read by the website administrator only, and it will be closed. For a request to the co-owned building, you will open a new case.',
	'Garder privé': 'Keep private',
	'L’éditeur propose de reclasser ce dossier en « {categorie} » : il ne semble pas concerner le site, mais la copropriété.':
		'The publisher suggests reclassifying this case as “{categorie}”: it does not seem to be about the website, but about the co-owned building.',
	'Reclassé, il sera lu par : {qui}.': 'Once reclassified, it will be read by: {qui}.',
	'Reclasser en « {categorie} »': 'Reclassify as “{categorie}”',
};

/**
 * Le domaine « admin-4 » du catalogue anglais (#3301) : l’administration : à traiter, utilisateurs, connexion, fonctionnement et réglages du site. La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN_4: Record<string, string> = {
	Refuser: 'Refuse',
	'Motif du refus': 'Reason for refusal',
	'Groupe de la résidence': 'Residence group',
	Autre: 'Other',
	'📬 Arrivées par notification': '📬 Arrivals from notifications',
	'aucune notification envoyée ni suivie': 'no notification sent or followed',
	Canal: 'Channel',
	Notification: 'Notification',
	Arrivées: 'Arrivals',
	Comptes: 'Accounts',
	'Messages envoyés': 'Messages sent',
	'Les liens des courriels et des messages du groupe portent leur canal, et pour un courriel son type{tiret}jamais l’adresse ni l’identité du destinataire, et jamais un lien à usage unique (mot de passe oublié, vérification d’adresse).':
		'The links in emails and group messages carry their channel, and for an email its type{tiret}never the recipient’s address or identity, and never a single-use link (forgotten password, address verification).',
	'Une arrivée compte même si la personne doit d’abord se connecter. Un courriel envoyé à plusieurs personnes compte pour un message. Seuls les liens envoyés depuis la mise en place de l’étiquette sont comptés.':
		'An arrival counts even if the person must sign in first. An email sent to several people counts as one message. Only links sent since the tag was introduced are counted.',
	'Conservation : 30 jours.': 'Retention: 30 days.',
	'Logo enregistré': 'Logo saved',
	'Logo refusé': 'Logo rejected',
	'Retirer le logo': 'Remove the logo',
	'Le logo de la résidence sera supprimé, et celui de {plateforme} reprendra sa place partout.':
		'The residence logo will be deleted, and the {plateforme} logo will take its place everywhere.',
	'Retirer le logo sur fond sombre': 'Remove the dark background logo',
	'Ce dessin sera supprimé : sur un fond sombre, le logo de la résidence s’affichera de nouveau tel quel.':
		'This drawing will be deleted: on a dark background, the residence logo will again be shown as it is.',
	'Logo neutre rétabli': 'Neutral logo restored',
	'Logo sur fond sombre retiré': 'Dark background logo removed',
	'Logo sur fond normal': 'Logo on normal background',
	'Logo de la résidence': 'Residence logo',
	'Changer le logo': 'Change the logo',
	'Revenir au logo neutre': 'Go back to the neutral logo',
	'PNG ou JPEG, 2 Mo au plus, carré de préférence (512 px). Il remplace l’icône du menu et de l’écran de connexion, devient l’icône de l’onglet et de l’application installée, et figure sur les documents et en tête des courriels. Sans logo, celui de {plateforme}.':
		'PNG or JPEG, 2 MB at most, preferably square (512 px). It replaces the icon of the menu and of the sign-in screen, becomes the icon of the tab and of the installed app, and appears on documents and at the top of emails. Without a logo, the {plateforme} one.',
	'Logo sur fond sombre': 'Logo on dark background',
	'Ajouter un logo': 'Add a logo',
	'Facultatif. Le même dessin en traits clairs, sur fond transparent (PNG, 2 Mo au plus). Il remplace le logo partout où le fond est sombre : le site au thème sombre, l’en-tête des courriels, de la fiche arrivant et des affiches de hall, le manuel.':
		'Optional. The same drawing in light strokes, on a transparent background (PNG, 2 MB at most). It replaces the logo wherever the background is dark: the site in dark theme, the header of emails, of the newcomer sheet and of hall notices, the manual.',
	'L’aperçu montre ce qui s’y affiche aujourd’hui : le logo tel quel, avec son fond.':
		'The preview shows what is displayed there today: the logo as it is, with its background.',
	'Palettes indisponibles': 'Palettes unavailable',
	'Palette enregistrée': 'Palette saved',
	'Palette de couleurs': 'Colour palette',
	'Les couleurs du site, des courriels et des affiches de hall. Le style ne change pas ; le choix s’applique aussitôt, et chaque résident garde son thème clair ou sombre.':
		'The colours of the site, of emails and of hall notices. The style does not change; the choice applies at once, and each resident keeps their light or dark theme.',
	'Supprimer le compte': 'Delete the account',
	'Le compte de {nom} et ses données personnelles seront effacés définitivement ; ses contributions collectives restent, sans son nom.':
		'The account of {nom} and their personal data will be permanently erased; their collective contributions remain, without their name.',
	'Demandée le': 'Requested on',
	'Ouverture du site': 'Opening the site',
	'Passage d’un écran à l’autre': 'Moving from one screen to another',
	'Données affichées': 'Data displayed',
	'⏱️ Durées d’affichage': '⏱️ Display times',
	'aucune mesure': 'no measurement',
	Mesure: 'Measurement',
	Médiane: 'Median',
	'3 sur 4 en moins de': '3 out of 4 in under',
	Mesures: 'Measurements',
	'Les écrans les plus lents': 'The slowest screens',
	Page: 'Page',
	'Mesuré dans le navigateur de chacun. « Ouverture » et « passage » s’arrêtent à l’écran prêt ; « Données affichées » part du même instant et va jusqu’à ses données principales posées, sur les écrans de premier niveau. Les comptes qui ont refusé la mesure d’audience n’envoient rien.':
		'Measured in each person’s browser. “Opening” and “moving” stop when the screen is ready; “Data displayed” starts at the same moment and runs until its main data is in place, on top-level screens. Accounts that refused audience measurement send nothing.',
	Actifs: 'Active',
	'Dupont, dupont@…': 'Smith, smith@…',
	'prénom, nom et adresse e-mail': 'first name, last name and email address',
	'Tous les types': 'All types',
	'Filtrer par type d’utilisateur': 'Filter by user type',
	'Tous comptes': 'All accounts',
	Compte: 'Account',
	'{affiches} / {n} utilisateur': '{affiches} / {n} user',
	'{affiches} / {n} utilisateurs': '{affiches} / {n} users',
	'{n} membre CS': "{n} co-owners' council member",
	'{n} membres CS': "{n} co-owners' council members",
	'Copro. résident': 'Resident co-owner',
	'Copro. bailleur': 'Landlord co-owner',
	'Votre mot de passe': 'Your password',
	'Étage où il habite': 'Floor they live on',
	'Nom du bailleur': 'Landlord’s name',
	'Compte actif': 'Active account',
	'Compte inactif': 'Inactive account',
	'+ CS': "+ Co-owners' council",
	'– CS': "– Co-owners' council",
	'+ Admin': '+ Admin',
	'– Admin': '– Admin',
	'+ Opérateur': '+ Operator',
	'– Opérateur': '– Operator',
	'Opérateur désigné par l’exploitant': 'Operator appointed by the server provider',
	'gère {site} : ses comptes, ses réglages, ses données.':
		'manages {site}: its accounts, its settings, its data.',
	'supervise l’instance{tiret}santé, tâches planifiées, base, inscription{tiret}sans lire les données des résidents.':
		'supervises the instance{tiret}health, scheduled tasks, database, registration{tiret}without reading residents’ data.',
	'Sur cette instance commune, l’exploitant du serveur le désigne.':
		'On this shared instance, the server provider appoints them.',
	Échec: 'Failure',
	Vigilance: 'Warning',
	"Actions d'accueil envoyées pour {nom}.": 'Welcome actions sent for {nom}.',
	'🏠 Accueil nouvel arrivant': '🏠 Newcomer welcome',
	"Déclenche : bienvenue, consignes de copropriété, demande d'étiquette BAL (syndic), demande d'interphone (CS), avec copie des démarches au résident.":
		"Triggers: welcome, co-owned building guidelines, letterbox label request (managing agent), intercom request (co-owners' council), with a copy of the steps to the resident.",
	'En cours…': 'In progress…',
	"Lancer les actions d'accueil": 'Start the welcome actions',
	'Compte refusé.': 'Account refused.',
	'Commande acceptée.': 'Order accepted.',
	'Commande refusée.': 'Order refused.',
	'Comptes en attente': 'Pending accounts',
	'Impossible d’afficher les comptes en attente': 'Unable to display pending accounts',
	'Aucun compte en attente': 'No pending account',
	'Tous les comptes ont été traités.': 'All accounts have been processed.',
	'Lots import': 'Units import',
	Inscription: 'Registration',
	'👤 Prop. : {nom}': '👤 Owner: {nom}',
	"{n} lot(s) trouvé(s) dans l'import": '{n} unit(s) found in the import',
	"Pas trouvé dans l'import Lots": 'Not found in the Units import',
	'Valider →': 'Approve →',
	"{n} lot(s) détecté(s) dans l'import": '{n} unit(s) detected in the import',
	"Commandes d'accès": 'Access orders',
	'Impossible d’afficher les commandes d’accès': 'Unable to display access orders',
	'Aucune commande en attente': 'No pending order',
	'Toutes les demandes d’accès ont été traitées.': 'All access requests have been processed.',
	Utilisateur: 'User',
	'Demandes de profil': 'Profile requests',
	'Impossible d’afficher les demandes de profil': 'Unable to display profile requests',
	'Aucune demande en attente': 'No pending request',
	'Toutes les demandes de modification de profil ont été traitées.':
		'All profile change requests have been processed.',
	'Suppressions de compte': 'Account deletions',
	'Impossible d’afficher les demandes de suppression': 'Unable to display deletion requests',
	'Toutes les demandes de suppression de compte ont été traitées.':
		'All account deletion requests have been processed.',
	'Page de connexion': 'Sign-in page',
	'Sous-titre de la page de connexion': 'Sign-in page subtitle',
	'Affiché sous le nom du site sur la page de connexion.':
		'Shown under the site name on the sign-in page.',
	'Configuration enregistrée.': 'Configuration saved.',
	'Erreur lors de la sauvegarde.': 'Error while saving.',
	'Ordre enregistré.': 'Position saved.',
	"Erreur lors de la sauvegarde de l'ordre.": 'Error while saving the position.',
	"Personnalisez l'icône, le label de navigation, le titre et la description de chaque page. Cliquer sur une entrée pour la modifier ; les autres se referment automatiquement.":
		'Customise the icon, the navigation label, the title and the description of each page. Click an entry to edit it; the others close automatically.',
	'Monter {page} dans le menu': 'Move {page} up in the menu',
	'Descendre {page} dans le menu': 'Move {page} down in the menu',
	"Cette page n'a pas d'entrée de menu : son ordre n'a pas de sens.":
		'This page has no menu entry: its position has no meaning.',
	'Navigation (barre de menu)': 'Navigation (menu bar)',
	'Label menu': 'Menu label',
	'Texte affiché dans la barre de navigation.': 'Text shown in the navigation bar.',
	'Titre de la page': 'Page title',
	"Titre de Page avec reprise de l'icône (de navigation du menu associé).":
		'Page title, with the icon (of the matching menu entry) repeated.',
	'Sous-titre affiché sous le titre de page. Mise en forme riche supportée (gras, italique, listes, liens).':
		'Subtitle shown under the page title. Rich formatting supported (bold, italics, lists, links).',
	'Label « {id} »': 'Label “{id}”',
	Descriptif: 'Description',
	"Labels et descriptifs de chaque onglet. Le descriptif apparaît sous les onglets quand l'onglet est actif.":
		'Labels and descriptions of each tab. The description appears under the tabs when the tab is active.',
	'Gestionnaire du site (administrateur)': 'Website administrator (admin)',
	"Aucun (utiliser l'e-mail administrateur)": 'None (use the administrator email)',
	"Choisi parmi les administrateurs : il reçoit ce qui demande un geste dans l'administration{tiret}comptes à valider, alertes système, bogues signalés si l'option est activée.":
		'Chosen among the administrators: they receive what needs action in the administration{tiret}accounts to approve, system alerts, reported bugs if the option is enabled.',
	'E-mail administrateur': 'Administrator email',
	"Adresse de secours utilisée si aucun utilisateur gestionnaire du site n'est sélectionné.":
		'Fallback address used if no user is selected as website administrator.',
	"Délai d'archivage automatique (jours)": 'Automatic archiving delay (days)',
	"Un contenu terminé quitte les listes actives et bascule dans les {archives} après ce délai (défaut : 30 jours). Il s'applique à {site} : actualités, dossiers résolus, petites annonces vendues ou données, idées décidées, sondages clôturés, événements passés et affiches de hall envoyées. Un contenu {annule} est archivé immédiatement, sans attendre{tiret}et le bouton 📦 archive à la main, quel que soit ce réglage.":
		'Finished content leaves the active lists and moves to the {archives} after this delay (default: 30 days). It applies to {site}: news, resolved cases, classified ads sold or given away, ideas decided, closed polls, past events and hall notices sent. Content that is {annule} is archived immediately, without waiting{tiret}and the 📦 button archives by hand, whatever this setting.',
	'tout le site': 'the whole site',
	annulé: 'cancelled',
	'Délai de relance syndic (jours)': 'Managing agent reminder delay (days)',
	"Nombre de jours sans mise à jour d'un dossier destinataire-syndic avant qu'il apparaisse dans la liste de relance de l'Espace CS (défaut : 30 jours).":
		"Number of days without an update on a case addressed to the managing agent before it appears in the reminder list of the Co-owners' council area (default: 30 days).",
	'Notifier si un bug (Dossiers)': 'Notify on a bug (Cases)',
	"Envoie un e-mail au gestionnaire du site sélectionné (ou à l'adresse administrateur de secours) uniquement pour les dossiers de catégorie « Bug ». Un dossier marqué {urgence} Urgent ne déclenche pas cette notification{tiret}l'urgence est une case, pas une catégorie.":
		'Sends an email to the selected website administrator (or to the fallback administrator address) only for cases in the “Bug” category. A case marked {urgence} Urgent does not trigger this notification{tiret}urgency is a tick box, not a category.',
	'Notifier si un nouvel utilisateur est créé': 'Notify when a new user is created',
	"Envoie un e-mail au gestionnaire du site sélectionné (ou à l'adresse administrateur de secours) lorsqu'un nouveau compte est créé et mis en attente de validation.":
		'Sends an email to the selected website administrator (or to the fallback administrator address) when a new account is created and awaits approval.',
	//  Les visites comptées sans nom (#4287).
	'Visites anonymes, 30 derniers jours': 'Anonymous visits, last 30 days',
	'Visites anonymes indisponibles pour le moment.': 'Anonymous visits unavailable for now.',
	'Rien n’est affiché tant que moins de {n} comptes sont anonymes.':
		'Nothing is shown while fewer than {n} accounts are anonymous.',
	'Aucun chiffre inférieur à {n} n’est affiché, ni celui d’un groupe de moins de {n} comptes.':
		'No figure below {n} is shown, nor that of a group with fewer than {n} accounts.',
	Appareil: 'Device',
	Visites: 'Visits',
};

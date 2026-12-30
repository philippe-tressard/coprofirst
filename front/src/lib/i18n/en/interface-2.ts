/**
 * Le domaine « interface » du catalogue anglais, suite (#3300) : les textes PAR DÉFAUT des
 * pages — titre, descriptif, onglets et leurs groupes (`PAGES`, `#lib/pages`,
 * `#lib/pages-roles`), traduits par `getPageConfig(…, $t)`. Le balisage d’un descriptif
 * est gardé à l’identique. Contrôle : `npm run lint:catalogue`.
 */
export const INTERFACE_2: Record<string, string> = {
	'Votre espace numérique de résidence : actualités, demandes, accès et gouvernance de votre copropriété en un seul endroit.':
		"Your residence's digital space: news, requests, access and governance of your co-owned building in one place.",
	'Ma résidence': 'My residence',
	'Informations, plans et documents de la copropriété.':
		'Information, plans and documents of the co-owned building.',
	'🏢 Fiche': '🏢 Details',
	'📒 Carnet d’entretien': '📒 Maintenance log',
	'Ce qui a été entretenu, réparé et contrôlé dans la résidence — et ce qui ne l’a pas été.':
		'What has been maintained, repaired and inspected in the residence — and what has not.',
	'⚖️ Règlement': '⚖️ Rules',
	"Posez la question sur le règlement de copropriété (« ai-je le droit de… ? ») : l'assistant répond en juriste, d'après le texte chargé ici, avec les extraits et les pages qui justifient sa réponse. Une réponse relue pourra rejoindre la FAQ par le CS.":
		"Ask a question about the co-ownership rules (“am I allowed to…?”): the assistant answers as a lawyer would, from the text uploaded here, with the excerpts and pages that support its answer. A reviewed answer can be added to the FAQ by the co-owners' council.",
	'Mes dossiers': 'My cases',
	'Les actualités du conseil syndical et les dossiers de la résidence : signalez un problème, posez une question, suivez l’avancement.':
		"The co-owners' council's news and the residence's cases: report an issue, ask a question, follow progress.",
	'📋 Liste': '📋 List',
	'Les actualités et les dossiers en cours.': 'News and open cases.',
	'🗃️ Kanban': '🗃️ Kanban',
	'Les dossiers suivis, par état.': 'Cases being followed, by status.',
	'Les dossiers clos et les actualités passées.': 'Closed cases and past news.',
	'Vos lots (appartement, cave & parkings), vos badges Vigik et télécommandes de parking, la gestion locative des lots que vous donnez en location, et votre fiche.':
		'Your units (flat, cellar & parking spaces), your Vigik access fobs and car park remotes, the letting management of the units you let, and your record.',
	'🏠 Mes lots': '🏠 My units',
	'Situation de vos lots dans la résidence : appartements, caves et parkings.':
		'Your units in the residence: flats, cellars and parking spaces.',
	'🏷️ Mes badges d’accès (Vigik)': '🏷️ My access fobs (Vigik)',
	'Vos badges Vigik : ceux que vous détenez (tableau ci-dessous), vos demandes (bouton « + Nouvel accès », en haut à droite, pour obtenir un badge supplémentaire) et vos déclarations (bouton « + Déclarer un accès », pour signaler un badge que vous détenez déjà). <a href="/faq#badge-prix" style="font-size:.85rem">Quel prix pour un badge ou une télécommande ?</a>':
		'Your Vigik access fobs: those you hold (table below), your requests (“+ New access” button, top right, to obtain an extra access fob) and your declarations (“+ Declare an access” button, to report an access fob you already hold). <a href="/faq#badge-prix" style="font-size:.85rem">How much does an access fob or a remote cost?</a>',
	'📡 Télécommandes de parking': '📡 Car park remotes',
	'Vos télécommandes de parking : celles que vous détenez (tableau ci-dessous), vos demandes (bouton « + Nouvel accès », en haut à droite, pour obtenir une télécommande supplémentaire) et vos déclarations (bouton « + Déclarer un accès », pour signaler une télécommande que vous détenez déjà). <a href="/faq#badge-prix" style="font-size:.85rem">Quel prix pour un badge ou une télécommande ?</a>':
		'Your car park remotes: those you hold (table below), your requests (“+ New access” button, top right, to obtain an extra remote) and your declarations (“+ Declare an access” button, to report a remote you already hold). <a href="/faq#badge-prix" style="font-size:.85rem">How much does an access fob or a remote cost?</a>',
	'📋 Gestion locative': '📋 Lettings',
	'Suivi de vos baux, locataires et documents de gestion locative.':
		'Follow-up of your leases, tenants and letting documents.',
	'🗂️ Ma fiche': '🗂️ My record',
	'Vos informations réunies sur une seule page : coordonnées, lots, baux, badges, dossiers, participation et compte. Elle s’exporte en PDF.':
		'Your information on a single page: contact details, units, leases, access fobs, cases, participation and account. It can be exported as a PDF.',
	"Coordonnées des membres du Conseil Syndical et du Syndic. En cas d'urgence, contactez le syndic directement par téléphone. Sinon, faites une demande depuis la plateforme.":
		"Contact details of the co-owners' council members and the managing agent. In an emergency, phone the managing agent directly. Otherwise, make a request from the platform.",
	'Intervenants de la résidence et leurs contrats de maintenance (avec synthèse IA du contrat) et documents contractuels.':
		"The residence's contractors and their maintenance contracts (with an AI summary of the contract) and contractual documents.",
	'🔧 Prestataires': '🔧 Contractors',
	"Intervenants et contrats d'entretien de la résidence.":
		"The residence's contractors and maintenance contracts.",
	'📄 Contrats': '📄 Contracts',
	"Contrats d'entretien en cours, leur échéance et leurs documents.":
		'Current maintenance contracts, their end dates and their documents.',
	'💧 Consommations': '💧 Consumption',
	'Suivi des relevés de compteurs et abonnements de la résidence.':
		'Meter readings and subscriptions of the residence.',
	'Sondages, boîte à idées, petites annonces entre résidents, et votre avis sur l’application.':
		'Polls, ideas box, classifieds between residents, and your feedback on the app.',
	'📊 Sondages': '📊 Polls',
	'Participez aux votes et consultations de la copropriété.':
		'Take part in the votes and consultations of the co-owned building.',
	'💡 Boîte à idées': '💡 Ideas box',
	'Proposez et soutenez des idées pour améliorer la vie en résidence.':
		'Suggest and support ideas to improve life in the residence.',
	'🏷️ Petites annonces': '🏷️ Classifieds',
	'Achetez, vendez ou donnez des objets entre résidents.':
		'Buy, sell or give away items between residents.',
	'⭐ Avis': '⭐ Feedback',
	'Votre avis sur l’application : ce qui vous aide, ce qui vous manque.':
		'Your feedback on the app: what helps you, what you miss.',
	'Réponses aux questions fréquentes sur la vie en résidence, les services et la réglementation de la copropriété.':
		'Answers to frequently asked questions about life in the residence, its services and the regulations of the co-owned building.',
	'Espace Conseil Syndical (CS)': "Co-owners' council area",
	'Tableau de bord des membres du Conseil Syndical (CS) : suivi des comptes, reporting, relance syndic et demandes d\'accès — réservé au Conseil Syndical. Les dossiers de la résidence se traitent depuis la page <a href="/tickets">Dossiers</a>.':
		"Dashboard for co-owners' council members: account follow-up, reporting, managing agent reminders and access requests — reserved for the co-owners' council. The residence's cases are handled from the <a href=\"/tickets\">Cases</a> page.",
	//  Les rubriques des onglets du conseil (arbitrage n° 135).
	'📥 À traiter': '📥 To handle',
	'🏠 Lots & occupants': '🏠 Units & occupants',
	'🔑 Accès & matériel': '🔑 Access & equipment',
	'📣 Conseil': "📣 Co-owners' council",
	'✅ Comptes & accès': '✅ Accounts & access',
	"Comptes en attente, demandes d'accès et validations à traiter.":
		'Pending accounts, access requests and approvals to handle.',
	'🏷️ Badges & télécommandes': '🏷️ Access fobs & remotes',
	'Tous les badges Vigik et télécommandes de la copropriété, avec leur porteur et leur lot, à tenir à jour et à exporter. Le fichier du syndic s’importe depuis l’administration (Admin › Imports).':
		"All Vigik access fobs and remotes of the co-owned building, with their holder and their unit, to keep up to date and export. The managing agent's file is imported from the administration (Admin › Imports).",
	'📊 Reporting': '📊 Reporting',
	'Synthèses et indicateurs du conseil syndical, de l’état des dossiers ouverts aux échéances des contrats — à consulter ou à exporter.':
		"Summaries and indicators for the co-owners' council, from the status of open cases to contract end dates — to view or export.",
	'📄 Annonces Hall': '📄 Hall notices',
	"Créez une annonce à afficher dans le hall des bâtiments : PDF à la charte de la résidence, envoyé par mail aux membres du CS concernés, puis conservé dans l'historique.":
		"Create a notice to display in the hall of the blocks: a PDF in the residence's house style, emailed to the co-owners' council members concerned, then kept in the history.",
	'📒 Annuaire CS & Syndic': "📒 Co-owners' council & managing agent directory",
	'Coordonnées des membres du CS et du syndic.':
		"Contact details of the co-owners' council members and the managing agent.",
	'📨 Courriels dossiers': '📨 Case emails',
	"Ce que le site a fait de chaque message reçu à l'adresse des dossiers — réponses du syndic, fils transférés par le conseil : ajouté à un dossier, refusé ou ignoré, et pourquoi. Un message refusé se corrige puis se transfère de nouveau.":
		"What the site did with each message received at the cases address — replies from the managing agent, threads forwarded by the co-owners' council: added to a case, rejected or ignored, and why. A rejected message can be corrected and then forwarded again.",
	Paramétrage: 'Settings',
	'Administration de la plateforme, réservée aux admins : ce qui attend un geste, les utilisateurs et leur activité, la configuration du site et ses référentiels.':
		'Platform administration, reserved for admins: what awaits an action, users and their activity, the site configuration and its reference data.',
	'À traiter': 'To handle',
	"Ce qui attend un geste de l'administrateur : chaque demande en attente, rangée dans sa file.":
		'What awaits an action from the administrator: each pending request, sorted into its queue.',
	'👥 Personnes': '👥 People',
	Utilisateurs: 'Users',
	'Tous les comptes : statut, bâtiment, rôles, modification et suppression.':
		'All accounts: status, block, roles, editing and deletion.',
	'Audit lots': 'Unit audit',
	'Les associations entre comptes et lots, pour repérer et retirer les affectations erronées.':
		'The links between accounts and units, to spot and remove wrong assignments.',
	Télémétrie: 'Telemetry',
	"Statistiques d'utilisation : qui utilise quoi, et quand — par jour, sur 30 jours, sur 12 mois ou par année.":
		'Usage statistics: who uses what, and when — per day, over 30 days, over 12 months or per year.',
	Imports: 'Imports',
	'Charger un tableur du syndic ou du règlement de copropriété, et le rapprocher des lots.':
		'Upload a spreadsheet from the managing agent or of the co-ownership rules, and match it to the units.',
	'📥 Imports': '📥 Imports',
	Identité: 'Identity',
	"L'identité et les références de la copropriété : nom, adresse, logo, syndic.":
		'The identity and references of the co-owned building: name, address, logo, managing agent.',
	'🏢 Copropriété': '🏢 Co-owned building',
	Périmètres: 'Scopes',
	"L'arborescence des bâtiments et des espaces que l'on peut viser.":
		'The tree of blocks and spaces that can be targeted.',
	Équipements: 'Equipment',
	'Ce sur quoi l’on intervient — ascenseur, chauffage, plomberie… : leur nom, leur icône, et les périmètres où ils se trouvent.':
		'What work is done on — lift, heating, plumbing…: their name, their icon, and the scopes where they are.',
	'Les lots selon le règlement — ce qui les dessert, leurs périmètres, et ce qui ne tombe pas juste.':
		'The units according to the rules — what serves them, their scopes, and what does not add up.',
	Fonctionnement: 'General',
	'Les délais d’archivage et de relance, le gestionnaire du site et les alertes qu’il reçoit.':
		'Archiving and reminder delays, the website administrator and the alerts they receive.',
	'Pages légales': 'Legal pages',
	'Les mentions légales et la politique de confidentialité.':
		'The legal notice and the privacy policy.',
	"Les services de la copropriété sur un seul écran : ce qui est activé, ce qu'on perd en le coupant, et le lien vers ses réglages.":
		"The co-owned building's services on a single screen: what is switched on, what you lose by switching it off, and the link to its settings.",
	'🔌 Services': '🔌 Services',
	Courriel: 'Email',
	"L'envoi des courriels et la relève des réponses par courriel.":
		'Sending emails and collecting replies by email.',
	WhatsApp: 'WhatsApp',
	'Le canal de diffusion de la résidence : connexion du groupe et pied des messages.':
		"The residence's broadcast channel: group connection and message footer.",
	'Assistant IA': 'AI assistant',
	"Le fournisseur, la clé et le réglage de chaque usage de l'assistant.":
		'The provider, the key and the setting of each use of the assistant.',
	'Menu et pages': 'Menu and pages',
	"L'icône, le libellé de menu, le titre, la description et les onglets de chaque page, et leur ordre dans le menu.":
		'The icon, menu label, title, description and tabs of each page, and their position in the menu.',
	'🎨 Présentation': '🎨 Appearance',
	'Connexion et pied de page': 'Sign-in and footer',
	'Le sous-titre de la page de connexion, et ce que dit le pied de chaque page.':
		'The subtitle of the sign-in page, and what the footer of each page says.',
	'Modèles e-mail': 'Email templates',
	"Le texte et la mise en page de chaque courriel envoyé par le site, avec l'historique des envois.":
		'The text and layout of each email sent by the site, with the sending history.',
	Installation: 'Installation',
	'Cette installation : son rôle, sa version, son inscription au registre et son bail.':
		'This installation: its role, its version, its registration in the registry and its lease.',
	'🛠 Exploitation': '🛠 Operations',
	Maintenance: 'Maintenance',
	"Le suivi technique de l'installation et la garde de ses données — chacun y voit ce que son rôle lui ouvre.":
		'Technical monitoring of the installation and safekeeping of its data — everyone sees what their role gives them access to.',
	Installations: 'Installations',
	'Les installations CoproFirst inscrites au registre de la référence : leur état, leur contrat, leurs services.':
		'The CoproFirst installations registered with the reference installation: their status, their contract, their services.',
	"Gestion des accès délégués pour les proches aidants : un proche peut consulter à votre place ce qui vous est adressé, sans pouvoir agir en votre nom ni que cela constitue une procuration d'assemblée générale.":
		'Management of delegated access for carers: a relative can view what is addressed to you in your place, without being able to act on your behalf, and without this being a proxy for the general meeting.',
	'Mon profil': 'My profile',
	'Vos informations personnelles (mot de passe, lots...), sécurité du compte et préférences de notifications.':
		'Your personal information (password, units...), account security and notification preferences.',
	'Vos alertes et messages.': 'Your alerts and messages.',
	'Mon profil — ajouter une photo': 'My profile — add a photo',
	'Cette adresse ne correspond à aucun onglet de cette page.':
		'This address does not match any tab on this page.',
	'Mon profil — ajouter une photo de profil': 'My profile — add a profile photo',
};

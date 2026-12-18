/**
 * Le domaine « admin-2 » du catalogue anglais (#3301) : l’administration : installations, équipements, assistant IA et sa consommation. La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN_2: Record<string, string> = {
	// ── Équipements (`OngletEquipements`, `CarteEquipement`, `ChampsEquipement`, `ApercuEquipement`)
	'Nouvel équipement': 'New equipment',
	'Sur la carte d’un contrat': 'On a contract card',
	'Contrat d’entretien — {libelle}': 'Maintenance contract — {libelle}',
	'Sur la fiche d’un prestataire': 'On a contractor record',
	'Rendre à la saisie — l’équipement revient dans les sélecteurs':
		'Return to entry — the equipment comes back in the selectors',
	'Le code s’en sert : il ne se retire pas': 'The code uses it: it cannot be withdrawn',
	Système: 'System',
	'Contrats seulement': 'Contracts only',
	'Supprimer l’équipement': 'Delete the equipment',
	'Supprimer — plus rien ne le cite': 'Delete — nothing refers to it any more',
	'Recherche de ce qui le cite…': 'Looking for what refers to it…',
	'Utilisé par': 'Used by',
	'{n} contrat(s)': '{n} contract(s)',
	'{n} dossier(s)': '{n} case(s)',
	'{n} prestataire(s)': '{n} contractor(s)',
	'utilisé par {contrats} contrat(s), {affaires} dossier(s) et {prestataires} prestataire(s).':
		'used by {contrats} contract(s), {affaires} case(s) and {prestataires} contractor(s).',
	'non modifiable : il est enregistré dans les contrats, les dossiers et les prestataires.':
		'cannot be changed: it is stored in contracts, cases and contractors.',
	'déduit du libellé, figé à l’enregistrement.': 'derived from the label, fixed when saved.',
	'Icône et abréviation': 'Icon and abbreviation',
	Abréviation: 'Abbreviation',
	'Le mot de la gouttière des cartes, en capitales': 'The word in the card gutter, in capitals',
	'{n} caractères au plus. Vide, c’est le début du libellé.':
		'{n} characters at most. Left empty, it is the start of the label.',
	'Périmètres concernés': 'Areas concerned',
	'Où se trouve l’équipement. Dans un dossier, choisir l’un propose l’autre, jamais à la place d’un choix déjà fait.':
		'Where the equipment is. In a case, choosing one suggests the other, never in place of a choice already made.',
	'rang {n}': 'rank {n}',
	'Les plus petits d’abord, dans les listes où l’on choisit.':
		'Smallest first, in the lists where you choose.',
	'Équipement ajouté': 'Equipment added',
	'Équipement enregistré': 'Equipment saved',
	'Ascenseur, chauffage…': 'Lift, heating…',
	'le libellé, le code, l’abréviation': 'the label, the code, the abbreviation',
	'Impossible d’afficher les équipements': 'Unable to display the equipment',
	'Aucun équipement ne correspond': 'No equipment matches',
	'Aucun équipement': 'No equipment',
	'Ajoutez-en un : contrats et dossiers le proposeront aussitôt.':
		'Add one: contracts and cases will offer it straight away.',
	'Aucun équipement proposé à la saisie': 'No equipment offered for entry',
	'Les équipements retirés sont rangés ci-dessous.': 'Withdrawn equipment is kept below.',

	// ── Choix d’une icône (`ChampIcone`, `GrilleIcones`)
	'{nom} (absente du catalogue)': '{nom} (not in the catalogue)',
	"Affichée dans le menu {et} avant le titre en haut de la page (c'est la même). Les {n} icônes proposées sont celles que le site embarque : elles fonctionnent aussi dans les documents imprimés, qui partagent le même catalogue.":
		'Shown in the menu {et} before the title at the top of the page (it is the same one). The {n} icons offered are those the site ships with: they also work in printed documents, which share the same catalogue.',
	'Aucune icône': 'No icon',

	// ── Ce qu’évoque une icône (`ICONES_EQUIPEMENT`, #lib/equipements ; `ICONES_PERIMETRE`, #lib/perimetres)
	Ascenseur: 'Lift',
	Chauffage: 'Heating',
	Climatisation: 'Air conditioning',
	'VMC, ventilation': 'Mechanical ventilation',
	'Eau, plomberie': 'Water, plumbing',
	'Compteurs, relevés': 'Meters, readings',
	Électricité: 'Electricity',
	Éclairage: 'Lighting',
	Jardin: 'Garden',
	'Sécurité incendie': 'Fire safety',
	Extincteurs: 'Fire extinguishers',
	'Désenfumage, skydome': 'Smoke extraction, skydome',
	Défibrillateur: 'Defibrillator',
	'Interphone, alarme': 'Intercom, alarm',
	Vidéosurveillance: 'CCTV',
	'Antenne, télévision': 'Aerial, television',
	'Fibre, internet': 'Fibre, internet',
	'Boîtes aux lettres': 'Letterboxes',
	'Porte, menuiserie': 'Door, joinery',
	'Volets, stores': 'Shutters, blinds',
	'Portail, clôture': 'Gate, fence',
	'Serrurerie, accès': 'Locksmithing, access',
	'Contrôle d’accès': 'Access control',
	Parking: 'Car park',
	'Véhicules, recharge': 'Vehicles, charging',
	'Bornes de recharge': 'Charging points',
	Vélos: 'Bikes',
	'Toiture, bâti': 'Roof, structure',
	'Peinture, ravalement': 'Painting, facade renovation',
	Escalier: 'Staircase',
	'Local technique': 'Plant room',
	'Stockage, caves': 'Storage, cellars',
	'Poubelles, ordures': 'Bins, refuse',
	'Tri sélectif': 'Recycling',
	Nettoyage: 'Cleaning',
	'Dératisation, nuisibles': 'Pest control',
	Piscine: 'Swimming pool',
	'Machinerie, pompe': 'Machinery, pump',
	Travaux: 'Works',
	'Gestion, syndic': 'Management, managing agent',
	'Entretien, autre': 'Maintenance, other',
	'Hall, porte': 'Hall, door',
	'Paliers, étages': 'Landings, floors',
	'Cave, stockage': 'Cellar, storage',
	'Local poubelles': 'Bin store',
	'Local vélos': 'Bike store',
	'Parking public': 'Public car park',
	Cheminement: 'Pathway',
	Toiture: 'Roof',
	'Terrasse, balcon': 'Terrace, balcony',
	Eau: 'Water',
	'Divers technique': 'Miscellaneous technical',

	// ── Le contrat de référence d’une section de la fiche (`SectionContratReference`)
	'n° {numero}': 'no. {numero}',
	'— résilié': '— terminated',
	'Contrat de référence': 'Reference contract',
	'— aucun —': '— none —',
	modification: 'changing',
	"Aucun contrat de ce type n'est enregistré.": 'No contract of this type is recorded.',
	'Télécharger le document du contrat': 'Download the contract document',
	'Aucun contrat désigné.': 'No contract designated.',

	// ── Cette installation (`CarteInstallation`) — « bail » : lease
	Essai: 'Trial',
	Limitée: 'Limited',
	Suspendue: 'Suspended',
	'Installation inscrite : {identifiant}': 'Installation registered: {identifiant}',
	'Bail demandé à la référence.': 'Lease requested from the reference.',
	'À jour sur {branche}': 'Up to date on {branche}',
	'{n} commit(s) de retard sur {branche}': '{n} commit(s) behind {branche}',
	'Écart : {detail}': 'Gap: {detail}',
	'Non vérifié — {detail}': 'Not checked — {detail}',
	Rôle: 'Role',
	'suit {branche}': 'follows {branche}',
	'{variable} n’est pas déclaré dans le {env} de l’installation : {reference} ou {replique}.':
		'{variable} is not declared in the {env} of the installation: {reference} or {replique}.',
	'Copropriétés servies': 'Co-owned buildings served',
	'Une seule': 'Only one',
	'Installation commune': 'Shared installation',
	'Installation commune ({n})': 'Shared installation ({n})',
	'Décidé par l’exploitant du serveur ({fichier} dans le {env}), pas un réglage de l’administration.':
		'Decided by the server operator ({fichier} in the {env}), not an administration setting.',
	'En service depuis': 'In service since',
	'À jour ?': 'Up to date?',
	'Le service « Vérification de la version » s’active dans Administration › Services : seul le commit de l’image part vers le dépôt public.':
		'The “Version check” service is switched on in Administration › Services: only the image commit is sent to the public repository.',
	'Inscription au registre': 'Registration in the register',
	'Constaté seulement': 'Observed only',
	'sauf les services : une réplique n’allume que ceux que la référence autorise.':
		'except services: a replica only switches on those the reference allows.',
	'Appliqué : au plus {n} comptes actifs': 'Applied: at most {n} active accounts',
	'le suivant est refusé, aucun compte existant n’est touché. Aucun service ni mise à jour automatique.':
		'the next one is refused, no existing account is affected. No services and no automatic updates.',
	'Appliqué : lecture seule': 'Applied: read-only',
	'l’export reste ouvert à l’administrateur de la copropriété. Seule la référence la rétablit :':
		'export remains open to the administrator of the co-owned building. Only the reference reinstates it:',
	'Renouveler le bail': 'Renew the lease',
	'{bouton} le lui redemande.': '{bouton} asks it again.',
	'Appliqué : une réplique n’allume que les services que la référence autorise.':
		'Applied: a replica only switches on the services the reference allows.',
	Identifiant: 'Identifier',
	'canal {canal}': 'channel {canal}',
	'Services autorisés': 'Allowed services',
	'Bail jusqu’au': 'Lease until',
	'Renouvelé le': 'Renewed on',
	'Dernière erreur': 'Last error',
	Administrateur: 'Administrator',
	'Mettre à jour le contact': 'Update the contact',
	'Inscrire l’installation': 'Register the installation',
	'Demande…': 'Requesting…',
	'Le contact de l’administrateur de l’installation part à la référence ({url}), qui l’archive avec les conditions acceptées. Aucune donnée de résident n’en fait partie.':
		'The contact of the installation administrator is sent to the reference ({url}), which archives it with the accepted terms. No resident data is included.',
	'Conditions d’inscription, version {version}': 'Registration terms, version {version}',
	'J’accepte les conditions d’inscription (version {version})':
		'I accept the registration terms (version {version})',

	// ── Le registre des installations (`OngletInstallations`, `CarteRegistreInstallation`)
	'Dernier contact le {date}': 'Last contact on {date}',
	'Jamais revenue depuis son inscription': 'Never back since its registration',
	'dernier rapport le {date}': 'last report on {date}',
	'Version cible du prochain bail': 'Target version of the next lease',
	'Contrat v{version}': 'Contract v{version}',
	'Impossible d’afficher cette fiche': 'Unable to display this record',
	'{identifiant} supprimée. Son contrat reste archivé jusqu’à son échéance.':
		'{identifiant} deleted. Its contract remains archived until it expires.',
	'Ce qui motive la décision — il s’inscrit au journal.':
		'What prompts the decision — it is recorded in the log.',
	'{geste} : décision enregistrée. Elle part dans le prochain bail de {identifiant}.':
		'{geste}: decision saved. It goes out in the next lease of {identifiant}.',
	'Canal et version de {identifiant}': 'Channel and version of {identifiant}',
	'La version cible qui en découle part dans le prochain bail de l’installation.':
		'The resulting target version goes out in the next lease of the installation.',
	'Ce qui motive le réglage — il s’inscrit au journal.':
		'What prompts the setting — it is recorded in the log.',
	'Réglage enregistré. La version cible part dans le prochain bail de {identifiant}.':
		'Setting saved. The target version goes out in the next lease of {identifiant}.',
	'Services accordés à {identifiant}': 'Services granted to {identifiant}',
	'Ils partent dans le prochain bail de l’installation.':
		'They go out in the next lease of the installation.',
	'Ce qui motive le changement — il s’inscrit au journal.':
		'What prompts the change — it is recorded in the log.',
	'Services enregistrés. Ils partent dans le prochain bail de {identifiant}.':
		'Services saved. They go out in the next lease of {identifiant}.',
	'Le registre des installations n’est servi que par l’installation de référence, quand sa base et son nom dédié sont déclarés.':
		'The installation register is only served by the reference installation, once its database and dedicated name are declared.',
	'CF-000003, Durand, 2.144…': 'CF-000003, Durand, 2.144…',
	'identifiant, administrateur, version et canal': 'identifier, administrator, version and channel',
	'Aucune installation': 'No installations',
	'Aucune installation ne répond à ces réglages.': 'No installation matches these settings.',
	'Aucune installation ne s’est encore inscrite au registre.':
		'No installation has registered yet.',

	// ── La fiche d’une installation (`FicheRegistreInstallation`, `DistributionInstallation`)
	'{n} Mo': '{n} MB',
	Alertes: 'Alerts',
	'courriel à l’opérateur': 'email to the operator',
	Décision: 'Decision',
	'Un motif est demandé, et s’inscrit au journal.':
		'A reason is asked for, and recorded in the log.',
	'Supprimer retire l’installation de la liste ; seul le contrat accepté reste archivé, cinq ans après la résiliation.':
		'Delete removes the installation from the list; only the accepted contract stays archived, for five years after termination.',
	'La décision part dans le bail au prochain renouvellement de l’installation':
		'The decision goes out in the lease at the installation’s next renewal',
	'chaque nuit, ou quand son administrateur le demande.':
		'every night, or when its administrator asks for it.',
	'Services accordés': 'Services granted',
	'Une réplique n’allume que ce qui est coché ici, et seulement tant qu’elle est active. La vérification de la version reste toujours permise.':
		'A replica only switches on what is ticked here, and only while it is active. The version check is always allowed.',
	'Administrateur d’installation': 'Installation administrator',
	'Déclaré le': 'Declared on',
	'Aucun contact déclaré.': 'No contact declared.',
	'Dernier rapport nocturne': 'Last nightly report',
	'Reçu le': 'Received on',
	'dernière mise à jour : {date}': 'last update: {date}',
	Hébergement: 'Hosting',
	Disque: 'Disk',
	'{occupe} sur {total}': '{occupe} of {total}',
	Base: 'Database',
	Sauvegarde: 'Backup',
	'aucune connue': 'none known',
	Posture: 'Security posture',
	'{n} utilisateur actif sur {total}': '{n} active user out of {total}',
	'{n} utilisateurs actifs sur {total}': '{n} active users out of {total}',
	'Aucun rapport reçu : il part chaque nuit, avec le renouvellement du bail.':
		'No report received: it is sent every night, with the lease renewal.',
	'Contrat accepté': 'Accepted contract',
	'Version {version}, acceptée le {date} par {nom}':
		'Version {version}, accepted on {date} by {nom}',
	'empreinte {valeur}': 'fingerprint {valeur}',
	'Lire le texte archivé': 'Read the archived text',
	'Texte archivé des conditions, version {version}':
		'Archived text of the terms, version {version}',
	'Aucun contrat archivé.': 'No archived contract.',
	'Journal des décisions': 'Decision log',
	'Aucune décision.': 'No decisions.',
	'v{version} — publiée le {date}': 'v{version} — published on {date}',
	'v{version} — hors des versions proposées': 'v{version} — outside the offered versions',
	'Canal et version': 'Channel and version',
	'Version cible du prochain bail : {version}': 'Target version of the next lease: {version}',
	Vague: 'Wave',
	'Version fixée': 'Fixed version',
	'Une version fixée s’installe 7 jours après sa sortie':
		'A fixed version is installed 7 days after its release',
	'plus ancienne que celle qui tourne, c’est un ordre d’y revenir, sûr une version à la fois, les migrations n’étant compatibles qu’avec la précédente.':
		'older than the one running, it is an order to go back to it, safe one version at a time, since migrations are only compatible with the previous one.',
	'Urgence et Standard suivent les versions publiées, jamais en arrière : Urgence prend la dernière dès la nuit suivante, Standard attend ses 7 jours.':
		'Urgence and Standard follow published versions, never backwards: Urgence takes the latest the following night, Standard waits its 7 days.',
	'Seule une version publiée s’installe : elle a son archive de déploiement.':
		'Only a published version is installed: it has its deployment archive.',

	// ── Le vocabulaire du registre (`#lib/registre-installations`) : gestes, journal, gouttière
	'{n} alerte': '{n} alert',
	'{n} alertes': '{n} alerts',
	'Aucun service accordé': 'No services granted',
	'{n} service accordé': '{n} service granted',
	'{n} services accordés': '{n} services granted',
	'aucune — pas de mise à jour automatique': 'none — no automatic update',
	Résiliée: 'Terminated',
	"L'installation passe active : elle sort du mode limité à son prochain bail.":
		'The installation becomes active: it leaves limited mode at its next lease.',
	Suspendre: 'Suspend',
	'Lecture seule et export, plus aucun service — à son prochain bail.':
		'Read-only and export, no more services — at its next lease.',
	"L'installation redevient active à son prochain bail.":
		'The installation becomes active again at its next lease.',
	Résilier: 'Terminate',
	"Définitif : l'installation retombe en mode limité, et l'effacement de ses données revient à son exploitant.":
		'Final: the installation falls back to limited mode, and erasing its data is up to its operator.',
	"Définitif : l'installation quitte la liste ; ses coordonnées et ses rapports sont effacés. Le contrat accepté reste archivé cinq ans après la résiliation, puis s'efface de lui-même.":
		'Final: the installation leaves the list; its contact details and reports are erased. The accepted contract stays archived for five years after termination, then erases itself.',
	'Conditions acceptées': 'Terms accepted',
	'Clone signalé': 'Clone reported',
	Rétablie: 'Reinstated',
	Supprimée: 'Deleted',
	'Revenue après sa suppression': 'Back after its deletion',
	'Canal et version réglés': 'Channel and version set',
	'Canal avancé': 'Channel advanced',
	'Coordonnées effacées': 'Contact details erased',
	'Contrat archivé effacé': 'Archived contract erased',
	'Alerte signalée à l’opérateur': 'Alert reported to the operator',
	'Alerte levée': 'Alert cleared',
	'Canal Urgence': 'Urgence channel',
	'Version fixe': 'Fixed version',
	'RÉF.': 'REF.',
	'URG.': 'URG.',
	FIXE: 'FIXED',

	// ── Les points de conformité du rapport (`POSTURE`, `COPIE_HORS_MACHINE`, `CocheConformite`)
	Conforme: 'Compliant',
	'À corriger': 'To be fixed',
	'La mesure n’a pas pu se faire au dernier rapport : rien n’atteste ce point.':
		'The measurement could not be made in the last report: nothing attests to this point.',
	'Documentation d’API non publiée': 'API documentation not published',
	'Documentation d’API publiée': 'API documentation published',
	'Documentation d’API': 'API documentation',
	'/docs, /redoc et /openapi.json décrivent chaque route de l’API : une installation en service ne les sert pas (ENABLE_API_DOCS reste à false).':
		'/docs, /redoc and /openapi.json describe every API route: an installation in service does not serve them (ENABLE_API_DOCS stays at false).',
	'Cookie de session sécurisé': 'Secure session cookie',
	'Cookie de session non sécurisé': 'Insecure session cookie',
	'Cookie de session': 'Session cookie',
	'Le cookie de session porte le drapeau Secure : il ne voyage que sur une connexion chiffrée (HTTPS). COOKIE_SECURE ne se coupe que pour un essai en local.':
		'The session cookie carries the Secure flag: it only travels over an encrypted connection (HTTPS). COOKIE_SECURE is only switched off for a local trial.',
	'Clé secrète assez longue': 'Secret key long enough',
	'Clé secrète trop courte': 'Secret key too short',
	'Clé secrète': 'Secret key',
	'La clé qui signe les sessions de chaque copropriété fait au moins 32 caractères : plus courte, elle cède à une recherche exhaustive.':
		'The key that signs the sessions of each co-owned building is at least 32 characters long: any shorter, it gives way to a brute-force search.',
	'Lien vers le code source présent': 'Link to the source code present',
	'Lien vers le code source absent': 'Link to the source code missing',
	'Lien vers le code source': 'Link to the source code',
	'La licence AGPL (§13) oblige à offrir le code source à qui utilise l’application : un lien doit y mener depuis ses pages.':
		'The AGPL licence (§13) requires the source code to be offered to anyone who uses the application: a link must lead to it from its pages.',
	'Copie hors machine': 'Off-machine copy',
	'Aucune copie hors machine': 'No off-machine copy',
	'Sur un seul serveur, seule une copie de la sauvegarde posée ailleurs survit à la perte du disque ou de la machine.':
		'On a single server, only a copy of the backup kept elsewhere survives the loss of the disk or the machine.',
	"La liste des contrats n'a pas pu être chargée. Ce qui s'affiche ci-dessous reste juste ; seule la {modification} du choix est indisponible.":
		'The list of contracts could not be loaded. What is shown below remains correct; only {modification} the choice is unavailable.',
	'{code} est posé mais refusé : il n’est admis que pour un hôte local ou une base en mémoire.':
		'{code} is set but refused: it is only allowed for a local host or an in-memory database.',
};

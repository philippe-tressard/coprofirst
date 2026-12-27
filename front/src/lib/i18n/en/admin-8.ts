/**
 * Le domaine « admin-8 » du catalogue anglais (#3301) : l’administration, suite du domaine « admin-4 » (utilisateurs, réglages du site). La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN_8: Record<string, string> = {
	'{titre} à relire': '{titre} to be reviewed',
	'Relecture déclarée le {date}, sur le texte enregistré.':
		'Legal review declared on {date}, on the saved text.',
	'Aucune relecture déclarée, ou texte modifié depuis la dernière.':
		'No legal review declared, or text changed since the last one.',
	'Il manque encore ce que la liste dessous énumère, avec où le renseigner.':
		'Still missing what the list below sets out, with where to fill it in.',
	'Le constat n’a pas pu être relu.': 'The legal review status could not be reloaded.',
	'Relecture enregistrée.': 'Legal review saved.',
	'La relecture n’a pas pu être enregistrée.': 'The legal review could not be saved.',
	Relecture: 'Legal review',
	"Ces textes engagent le syndicat des copropriétaires : il en est le responsable, et l'opérateur de l'installation son sous-traitant. Relisez-les, complétez ce qui manque, enregistrez, puis déclarez-les relus.":
		'These texts commit the co-owners’ legal entity: it is the data controller, and the operator of the installation its processor. Review them, complete what is missing, save, then declare them reviewed.',
	'J’ai relu ces textes': 'I have reviewed these texts',
	'Identité nommée par les textes': 'Identity named by the texts',
	'Écrivez un champ entre doubles crochets': 'Write a field between double square brackets',
	": chaque page le remplace par sa valeur ci-dessous, ou par « À RENSEIGNER » s'il n'en a pas.":
		': each page replaces it with its value below, or with “À RENSEIGNER” if it has none.',
	'Adresse pour exercer ses droits': 'Address for exercising one’s rights',
	"Le champ {champ} : joignable sans compte, au nom du responsable du traitement{tiret}un droit d'effacement s'exerce souvent après la suppression du compte.":
		'The {champ} field: reachable without an account, on behalf of the data controller{tiret}a right to erasure is often exercised after the account has been deleted.',
	'À renseigner': 'To be filled in',
	'Contenu affiché sur {chemin}.': 'Content shown on {chemin}.',
	'Erreur auto-match': 'Auto-match error',
	'Rôle {role} ajouté à {nom}.': 'Role {role} added to {nom}.',
	'Rôle {role} retiré de {nom}.': 'Role {role} removed from {nom}.',
	'Utilisateur mis à jour.': 'User updated.',
	'Le compte de {nom} ({email}).': 'The account of {nom} ({email}).',
	'{nom} supprimé.': '{nom} deleted.',
	'{nom} banni définitivement de la communauté.': '{nom} permanently banned from the community.',
	'{nom} banni de la communauté pour 1 mois (probatoire).':
		'{nom} banned from the community for 1 month (probation).',
	'{nom} réautorisé à la communauté.': '{nom} allowed back into the community.',
	'Impossible d’afficher les utilisateurs': 'Unable to display users',
	'Aucun résultat': 'No results',
	'Rôles actifs': 'Active roles',
	'Ajouter / Retirer un rôle': 'Add / Remove a role',
	'🏠 Bailleur : {nom}': '🏠 Landlord: {nom}',
	'A changé de nom, avant : {nom}': 'Changed name, formerly: {nom}',
	'Confirmer son nouveau nom (avant : {nom})': 'Confirm their new name (formerly: {nom})',
	'Email non vérifié': 'Email not verified',
	"Supprimé trente jours après cet avertissement s'il ne se reconnecte pas":
		'Deleted thirty days after this warning if they do not sign in again',
	'⏳ Inactif, averti le {date}': '⏳ Inactive, warned on {date}',
	'Accueil nouvel arrivant': 'Newcomer welcome',
	'Rejouer auto-match lots': 'Rerun unit auto-match',
	'Autoriser la communauté': 'Allow the community',
	'Interdire la communauté': 'Ban from the community',
	'Banni définitivement — cliquer pour débannir': 'Permanently banned — click to unban',
	'Banni 1 mois (probatoire) — cliquer pour débannir':
		'Banned for 1 month (probation) — click to unban',
	'Ajouter le rôle {role} à {compte} ?': 'Add the role {role} to {compte}?',
	'Retirer le rôle {role} de {compte} ?': 'Remove the role {role} from {compte}?',
	'votre compte': 'your account',
	"Vous n'y garderez que la supervision de la plateforme.":
		'You will keep only the supervision of the platform.',
	"Vous perdrez aussitôt l'accès à l'administration.":
		'You will lose access to the administration at once.',
	'Cette personne recevra une notification.': 'This person will receive a notification.',
	'Tous les administrateurs en seront prévenus par courriel.':
		'All administrators will be told by email.',
	"Modifier l'utilisateur": 'Edit the user',
	Loti: 'Units',
	'Rattaché à au moins un lot': 'Linked to at least one unit',
	'Aucun lot rattaché': 'No unit linked',
	TC: 'Remote',
	'Porte une télécommande': 'Holds a remote control',
	'Un parking, mais aucune télécommande': 'A parking space, but no remote control',
	'Sans objet : aucun parking': 'Not applicable: no parking space',
	'Porte un badge Vigik': 'Holds a Vigik access fob',
	'Un appartement, mais aucun Vigik': 'A flat, but no Vigik access fob',
	'Sans objet : aucun appartement': 'Not applicable: no flat',
	Bail: 'Lease',
	'Un bail enregistré': 'A lease on record',
	'Bailleur ou locataire, mais aucun bail enregistré': 'Landlord or tenant, but no lease on record',
	'Sans objet : ni bailleur, ni locataire': 'Not applicable: neither landlord nor tenant',
	'Par profil': 'By profile',
	'Par type de résident': 'By resident type',
	'👥 Qui vient': '👥 Who comes',
	'aucun compte mesuré': 'no account measured',
	'au-delà de 12 mois, on ne sait plus qui est venu':
		'beyond 12 months, we no longer know who came',
	'Venus / comptes': 'Came / accounts',
	'Un compte est « venu » s’il a ouvert au moins une page sur la période. Un compte peut avoir plusieurs profils : leurs lignes ne s’additionnent pas.':
		'An account “came” if it opened at least one page during the period. An account may have several profiles: their rows do not add up.',
	'{n} compte n’a pas donné son accord à la mesure d’audience : exclu du calcul.':
		'{n} account has not agreed to audience measurement: excluded from the calculation.',
	'{n} comptes n’ont pas donné leur accord à la mesure d’audience : exclus du calcul.':
		'{n} accounts have not agreed to audience measurement: excluded from the calculation.',
	'Impossible de lire les clés de charges': 'Unable to read the keys for service charges',
	'« {cle} » enregistrée': '“{cle}” saved',
	'Ce que le règlement ne dit pas : si le syndic appelle la clé en ce moment, et son libellé sur l’appel de fonds. « Mes lots » s’aligne ainsi sur ce que le copropriétaire reçoit.':
		'What the co-ownership rules do not say: whether the managing agent currently calls the key, and its label on the call for funds. “My units” thus matches what the co-owner receives.',
	'Impossible d’afficher les clés de charges': 'Unable to display the keys for service charges',
	'Aucune clé : elles entrent avec l’état descriptif (Admin › Imports).':
		'No key: they come with the description of division (Admin › Imports).',
	'Appelée par le syndic': 'Called by the managing agent',
	'Sur l’appel de fonds': 'On the call for funds',
	'Libellé de la ligne chez le syndic': 'Label of the line at the managing agent',
	'Toujours affichés : {raison}': 'Always shown: {raison}',
	'Monter « {element} »': 'Move “{element}” up',
	'Descendre « {element} »': 'Move “{element}” down',
	'Toujours affiché : {raison}': 'Always shown: {raison}',
	'Une pastille pleine est affichée, une pastille vide masquée. Les éléments au cadenas restent toujours : le logo et le nom signent le pied de page, la licence du logiciel et la loi imposent que les trois liens soient accessibles depuis chaque page{tiret}ils se déplacent comme les autres. Le logo et le nom se règlent plus haut, dans l’identité du site.':
		'A filled pill is shown, an empty pill hidden. Padlocked items always stay: the logo and the name sign the footer, the software licence and the law require the three links to be reachable from every page{tiret}they move like the others. The logo and the name are set further up, in the site identity.',
	'Année de création': 'Year of creation',
	'« © 2026 » cette année, « © 2026–2027 » l’an prochain. Vide : l’année en cours seule.':
		'“© 2026” this year, “© 2026–2027” next year. Empty: the current year only.',
	'Texte avant le nom': 'Text before the name',
	'Écrit devant le nom de la résidence, sans séparateur.':
		'Written in front of the residence name, without a separator.',
	'Texte libre': 'Free text',
	'Un texte court, placé sous le nom comme les autres mentions':
		'A short text, placed under the name like the other notices',
	'Aperçu du pied de page': 'Footer preview',
	'Logo et nom de la résidence': 'Residence logo and name',
	'ils signent le pied de page': 'they sign the footer',
	'© Année': '© Year',
	Version: 'Version',
	'Serveur (RPi)': 'Server (RPi)',
	'la licence AGPL impose d’offrir le code source de la version en service à qui utilise le site':
		'the AGPL licence requires offering the source code of the running version to whoever uses the site',
	'elles doivent rester accessibles depuis chaque page (LCEN, art. 6)':
		'they must remain reachable from every page (LCEN, art. 6)',
	'l’information des personnes doit rester accessible (RGPD, art. 13)':
		'informing people must remain possible (GDPR, art. 13)',
	'Sous le nom': 'Under the name',
	'Liens, à droite': 'Links, on the right',
	'💤 Comptes dormants et arrivants': '💤 Dormant accounts and newcomers',
	'Comptes dormants': 'Dormant accounts',
	'Sans visite depuis': 'No visit for',
	'{n} jours ou plus': '{n} days or more',
	'Dernière visite': 'Last visit',
	Jours: 'Days',
	'aucune depuis la validation': 'none since approval',
	'Retour des arrivants': 'Return of newcomers',
	'Comptes validés': 'Approved accounts',
	'Revenus sous {n} jours': 'Back within {n} days',
	'Jamais revenus': 'Never came back',
	'Délai pas encore écoulé': 'Delay not yet elapsed',
	'Taux de retour': 'Return rate',
	'Un compte est dormant quand ni sa dernière visite ni sa validation n’ont moins de 60 (ou 90) jours : un arrivant de la semaine ne l’est pas. Un arrivant est revenu s’il a ouvert une page dans les {n} jours suivant sa validation ; le taux ne compte que ceux dont le délai est écoulé ou qui sont déjà revenus.':
		'An account is dormant when neither its last visit nor its approval is less than 60 (or 90) days old: a newcomer from this week is not. A newcomer came back if they opened a page within {n} days of their approval; the rate only counts those whose delay has elapsed or who have already come back.',
	'Les onglets de paramétrage restent fermés : enregistrés vides, ils effaceraient la configuration.':
		'The settings tabs stay closed: saved empty, they would erase the configuration.',
	'Les numéros de bâtiment peuvent manquer dans les listes.':
		'Block numbers may be missing from the lists.',
	'Paramètres sauvegardés.': 'Settings saved.',
	'Statut actuel': 'Current status',
	'Bâtiment actuel': 'Current block',
	'Changement souhaité': 'Requested change',
	'Type : {statut}': 'Type: {statut}',
	'Bât. : {batiment}': 'Block: {batiment}',
	'donnees@example.com': 'data@example.com',
	'admin@example.com': 'admin@example.com',
};

/**
 * L'habillage commun, en anglais : menu, pied de page, bandeaux, page d'erreur (#3299).
 * La clé est le libellé français ; les termes de copropriété viennent du glossaire
 * (`GET /glossaire`). Contrôle : `npm run lint:catalogue`.
 */
export const HABILLAGE: Record<string, string> = {
	Accueil: 'Home',
	Résidence: 'Residence',
	Affaires: 'Cases',
	'Mes lots & accès': 'My units & access',
	Annuaire: 'Directory',
	Prestataires: 'Contractors',
	Communauté: 'Community',
	FAQ: 'FAQ',
	Délégations: 'Delegations',
	Notifications: 'Notifications',
	Profil: 'Profile',
	Déconnexion: 'Sign out',
	Menu: 'Menu',
	'Aller au contenu': 'Skip to content',
	'Pied de page': 'Footer',
	'À propos de CoproFirst': 'About CoproFirst',
	'Le site de présentation de CoproFirst, le logiciel qui fait tourner ce site':
		'The CoproFirst website, the software that runs this site',
	'Logiciel libre': 'Free software',
	'Le code source de la version en service': 'The source code of the version in use',
	'Mentions légales': 'Legal notice',
	Confidentialité: 'Privacy',
	Guide: 'Guide',
	'Guide PDF': 'PDF guide',
	'Installation suspendue': 'Installation suspended',
	'lecture seule': 'read-only',
	'Tout reste consultable, mais rien ne peut être ajouté ni modifié. L’administrateur de la copropriété peut en exporter les données ; l’opérateur de l’installation s’adresse à la référence pour la rétablir.':
		'Everything can still be viewed, but nothing can be added or changed. The co-owned building’s administrator can export its data; the installation’s operator contacts the reference installation to restore it.',
	Démonstration: 'Demo',
	'résidence fictive': 'fictional residence',
	"Ce que vous saisissez est visible des autres visiteurs et effacé chaque nuit. Aucun courriel, message WhatsApp ni appel à l'IA n'est réellement envoyé.":
		'What you enter is visible to other visitors and erased every night. No email, WhatsApp message or AI request is actually sent.',
	"Une nouvelle version de l'application est disponible.": 'A new version of the app is available.',
	'Rechargement…': 'Reloading…',
	Recharger: 'Reload',
	'Plus tard': 'Later',
	'Application iPhone': 'iPhone app',
	"L'application {nom} existe sur iPhone.": 'The {nom} app is available on iPhone.',
	"{annonce} Installez-la depuis l'App Store.": '{annonce} Install it from the App Store.',
	"Télécharger sur l'App Store": 'Download on the App Store',
	'Session expirée': 'Session expired',
	'Reconnectez-vous pour continuer.': 'Sign in again to continue.',
	'Accès refusé': 'Access denied',
	'Votre profil ne donne pas accès à cette page.':
		'Your profile does not give access to this page.',
	'Page introuvable': 'Page not found',
	'Cette adresse ne correspond à aucune page. Le lien est peut-être ancien, ou mal recopié.':
		'This address does not match any page. The link may be old, or mistyped.',
	'Une erreur est survenue': 'Something went wrong',
	'La page n’a pas pu s’afficher. Réessayez dans un instant.':
		'The page could not be displayed. Try again in a moment.',
	'Demande impossible': 'Request not possible',
	'Cette page ne peut pas répondre à cette demande.': 'This page cannot handle this request.',
	'Retour à l’accueil': 'Back to home',
	Réessayer: 'Try again',
	'erreur {code}': 'error {code}',
};

/**
 * Les replis du client API, en anglais (#3300) : ce que le front écrit quand l'API ne dit
 * rien d'utile (session expirée, 5xx, corps illisible). Un refus servi par l'API est déjà
 * dans la langue du compte (#3297) et ne passe pas par ici.
 * Contrôle : `npm run lint:catalogue`.
 */
export const API: Record<string, string> = {
	'Session expirée, veuillez vous reconnecter.': 'Session expired, please sign in again.',
	'Service momentanément indisponible. Veuillez réessayer dans quelques instants.':
		'Service temporarily unavailable. Please try again in a few moments.',
	'Une erreur est survenue. Si le problème persiste, contactez l’administrateur.':
		'Something went wrong. If the problem persists, contact the administrator.',
	'Erreur serveur': 'Server error',
	'Erreur lors de l’envoi du fichier': 'Error while uploading the file',
};

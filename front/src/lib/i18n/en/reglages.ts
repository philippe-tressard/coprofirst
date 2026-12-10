/**
 * Les réglages du Profil traduits au lot 4, en anglais : la langue elle-même (#3299).
 * La clé est le libellé français ; les termes de copropriété viennent du glossaire
 * (`GET /glossaire`). Contrôle : `npm run lint:catalogue`.
 */
export const REGLAGES: Record<string, string> = {
	Langue: 'Language',
	"Langue de l'interface": 'Interface language',
	"La langue n'a pas pu être enregistrée": 'The language could not be saved',
	'Ce choix vaut pour votre compte, sur tous vos appareils. Les textes rédigés par la copropriété restent dans leur langue.':
		'This choice applies to your account, on all your devices. Texts written by the co-owned building stay in their own language.',
	'La traduction anglaise couvre pour l’instant le menu, le pied de page et les écrans de connexion ; les autres écrans suivront.':
		'For now, the English translation covers the menu, the footer and the sign-in screens; the other screens will follow.',
};

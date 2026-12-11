/**
 * Les réglages du Profil traduits au lot 4, en anglais : la langue elle-même (#3299), et
 * « Automatique », qui la rend à l'appareil (#3301).
 * La clé est le libellé français ; les termes de copropriété viennent du glossaire
 * (`GET /glossaire`). Contrôle : `npm run lint:catalogue`.
 */
export const REGLAGES: Record<string, string> = {
	Langue: 'Language',
	"Langue de l'interface": 'Interface language',
	"La langue n'a pas pu être enregistrée": 'The language could not be saved',
	'Ce choix vaut pour votre compte, sur tous vos appareils. Les textes rédigés par la copropriété restent dans leur langue, sauf les consignes de l’arrivant quand le conseil syndical les a traduites.':
		'This choice applies to your account, on all your devices. Texts written by the co-owned building stay in their own language, except the newcomer instructions once the co-owners’ council has translated them.',
	'« Automatique » suit la langue de votre appareil (actuellement : {langue}).':
		'“Automatic” follows your device’s language (currently: {langue}).',
};

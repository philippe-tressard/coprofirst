//  Quitter un niveau dont le dessin n'est pas enregistré (#3931) : la même question, que l'on
//  change de niveau ou d'écran.
import { get } from 'svelte/store';
import { confirmer } from '#lib/confirmation.ts';
import { t as traduction } from '#lib/i18n/index.ts';

export async function abandonConfirme(): Promise<boolean> {
	const t = get(traduction);
	return await confirmer({
		message: t('Les changements de ce niveau ne sont pas enregistrés.'),
		libelleConfirmer: t('Quitter sans enregistrer'),
		danger: true,
	});
}

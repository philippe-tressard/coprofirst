//  Les contrôles du plan des lots, dits en phrases (#3931). L'API mesure et sert un code
//  (`utils/plan/controles.py`) ; la phrase est ici, dans la langue de l'écran.
import type { AlertePlan } from '#lib/api/index.ts';
import type { Traduire, TraduirePluriel } from '#lib/i18n/index.ts';
import { fmtNombre, fmtPourcent } from '#lib/utils.ts';

export function phraseAlerte(a: AlertePlan, t: Traduire, tn: TraduirePluriel): string {
	const mesure = a.mesure ?? 0;
	const [premier, second] = a.objets;
	switch (a.code) {
		case 'lots_non_places':
			return tn('{n} lot à placer : {lots}', '{n} lots à placer : {lots}', a.objets.length, {
				n: fmtNombre(a.objets.length),
				lots: a.objets.join(', '),
			});
		case 'ecart_tantiemes':
			return mesure > 0
				? t('{lot} : dessiné {ecart} plus grand que ne le disent ses tantièmes', {
						lot: premier,
						ecart: fmtPourcent(mesure),
					})
				: t('{lot} : dessiné {ecart} plus petit que ne le disent ses tantièmes', {
						lot: premier,
						ecart: fmtPourcent(-mesure),
					});
		case 'tantiemes_non_mesures':
			return t(
				'Surfaces non comparées aux tantièmes : aucune clé de charges ne donne une part à tous les lots du niveau',
			);
		case 'place_loin':
			return t('{lot} : à {n} m de sa circulation, une autre est plus proche', {
				lot: premier,
				n: fmtNombre(mesure),
			});
		case 'colonne_decalee':
			return t('La cage ne tombe pas à l’aplomb de celle des autres niveaux');
		case 'chevauchement':
			return t('{a} et {b} se chevauchent sur {n} m²', {
				a: premier,
				b: second,
				n: fmtNombre(mesure),
			});
		case 'hors_contour':
			return t('{lot} sort du contour de {n} m²', { lot: premier, n: fmtNombre(mesure) });
	}
}

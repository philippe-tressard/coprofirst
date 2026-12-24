/** Une case du schéma en coupe, telle que l'API la sert (#3855). Les lots sont inventés. */
import type { CaseLotCoupe } from '../src/lib/api';

export function lotDeCoupe(
	id: number,
	numero: string,
	nature: string,
	porte: string | null,
): CaseLotCoupe {
	const libelle = { logement: 'Logement', parking: 'Parking', cave: 'Cave' }[nature] ?? nature;
	return {
		id,
		numero,
		numero_usage: porte,
		nom_courant: null,
		nature,
		libelle_nature: libelle,
		nom_du_lot:
			[nature === 'parking' ? 'Place' : libelle, porte].filter(Boolean).join(' ') +
			` (lot ${numero})`,
		photos: [],
	};
}

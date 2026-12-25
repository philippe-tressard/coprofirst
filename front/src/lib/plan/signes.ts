//  Les signes du plan des lots (#3999) : le pictogramme de chacun et sa couleur. Leur nom, leur
//  place et leur direction sont servis (`utils/plan/signes.py`) — le rouge est celui du matériel
//  incendie, le vert celui des issues et du tri.
import type { NatureSigne, SignePlan } from '#lib/api/index.ts';

export interface Pictogramme {
	/** Un nom du catalogue `#lib/icones-svg.json`. */
	icone: string;
	fond: string;
}

const INCENDIE = 'var(--color-danger-plein)';
const VERT = 'var(--color-success-plein)';

/** Publiée aux apps : `tables-clients.json`, `signesPlan` (#4048). */
export const SIGNES_PLAN: Record<NatureSigne, Pictogramme> = {
	extincteur: { icone: 'fire-extinguisher', fond: INCENDIE },
	bac_sable: { icone: 'box', fond: INCENDIE },
	plan_incendie: { icone: 'file-text', fond: INCENDIE },
	bacs_tri: { icone: 'recycle', fond: VERT },
	sortie_parking: { icone: 'arrow-up', fond: VERT },
};

export const pictogrammeDe = (nature: NatureSigne): Pictogramme => SIGNES_PLAN[nature];

/** Les signes, écartés pour qu'aucune pastille de diamètre `diametre` (en mètres, au zoom présent)
 *  n'en couvre une autre : un bac à sable à un mètre de son extincteur disparaissait dessous sur
 *  un sous-sol entier (#4019). De près, chacun reste où il est posé. */
export function ecarter(signes: SignePlan[], diametre: number): SignePlan[] {
	const points = signes.map((s): [number, number] => [...s.point]);
	//  Écarter une paire peut en rapprocher une autre : quelques passes y suffisent.
	for (let passe = 0; passe < 20; passe++) {
		let bouge = false;
		points.forEach((a, i) => {
			for (const b of points.slice(i + 1)) {
				const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
				const ecart = Math.hypot(dx, dy);
				if (ecart >= diametre * 0.999) continue;
				const [ux, uy] = ecart ? [dx / ecart, dy / ecart] : [1, 0];
				const pas = (diametre - ecart) / 2;
				a[0] -= ux * pas;
				a[1] -= uy * pas;
				b[0] += ux * pas;
				b[1] += uy * pas;
				bouge = true;
			}
		});
		if (!bouge) break;
	}
	return signes.map((s, i) => ({ ...s, point: points[i] }));
}

//  Les signes du plan des lots (#3999) : le pictogramme de chacun et sa couleur. Leur nom, leur
//  place et leur direction sont servis (`utils/plan/signes.py`) — le rouge est celui du matériel
//  incendie, le vert celui des issues et du tri.
import type { NatureSigne } from '#lib/api/index.ts';

export interface Pictogramme {
	/** Un nom du catalogue `#lib/icones-svg.json`. */
	icone: string;
	fond: string;
}

const INCENDIE = 'var(--color-danger-plein)';
const VERT = 'var(--color-success-plein)';

const PICTOGRAMMES: Record<NatureSigne, Pictogramme> = {
	extincteur: { icone: 'fire-extinguisher', fond: INCENDIE },
	bac_sable: { icone: 'box', fond: INCENDIE },
	plan_incendie: { icone: 'file-text', fond: INCENDIE },
	bacs_tri: { icone: 'recycle', fond: VERT },
	sortie_parking: { icone: 'arrow-up', fond: VERT },
};

export const pictogrammeDe = (nature: NatureSigne): Pictogramme => PICTOGRAMMES[nature];

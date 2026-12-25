//  Les couleurs des zones du plan (#3931, spec §6) : la nature du lot, ou celle de la partie
//  commune — `ZonePlan.teinte`, servie, comme la légende qui la nomme. Des jetons, jamais une couleur en dur.
//  La table est PUBLIÉE aux apps (`tables-clients.json`, `teintesPlan`, #4048) : elle ne porte aucun
//  calcul CSS, qu'une app ne sait pas lire.
export interface Teinte {
	fond: string;
	trait: string;
}

interface TeintePubliee extends Teinte {
	/** Une couleur posée par-dessus `fond`, à l'opacité `part` (de 0 à 1). */
	voile?: { teinte: string; part: number };
}

export const TEINTES_PLAN: Record<string, TeintePubliee> = {
	logement: { fond: 'var(--color-primary-light)', trait: 'var(--color-primary)' },
	appartement: { fond: 'var(--color-primary-light)', trait: 'var(--color-primary)' },
	commerce: { fond: 'var(--fil-ambre-fond)', trait: 'var(--fil-ambre)' },
	cave: { fond: 'var(--fil-violet-fond)', trait: 'var(--fil-violet)' },
	parking: { fond: 'var(--fil-cyan-fond)', trait: 'var(--fil-cyan)' },
	//  Un box est une place entre des murs : la même teinte, soutenue, et un trait de mur (#3992).
	//  Le trait seul ne se voyait pas dans la case de la légende (demande du 24/12/2026, #4019).
	box: {
		fond: 'var(--color-surface)',
		trait: 'var(--color-text)',
		voile: { teinte: 'var(--fil-cyan)', part: 0.35 },
	},
	divers: { fond: 'var(--fil-rose-fond)', trait: 'var(--fil-rose)' },
	balcon: { fond: 'var(--fil-olive-fond)', trait: 'var(--fil-olive)' },
	terrasse: { fond: 'var(--fil-vert-fond)', trait: 'var(--fil-vert)' },
	escalier: { fond: 'var(--color-neutre-bordure)', trait: 'var(--color-text-muted)' },
	ascenseur: { fond: 'var(--color-border)', trait: 'var(--color-text-muted)' },
	cage: { fond: 'var(--color-neutre-bordure)', trait: 'var(--color-text-muted)' },
	local_technique: { fond: 'var(--color-jaune-fond)', trait: 'var(--color-jaune-texte)' },
	//  « Mes lots » (#3990) : le mien est un aplat d'or, comme un lot allumé, et saute aux yeux même
	//  sur un sous-sol entier ; les voisins s'effacent (#3999).
	mon_lot: { fond: 'var(--color-accent-plein)', trait: 'var(--color-text)' },
	autre_lot: { fond: 'var(--color-surface)', trait: 'var(--color-border)' },
	//  Toute autre partie commune — et une teinte que la table ne connaît pas.
	commune: { fond: 'var(--color-neutre-fond)', trait: 'var(--color-text-muted)' },
	//  Une zone de lot encore rattachée à aucun : elle attend, et cela se voit.
	lot: { fond: 'var(--color-surface)', trait: 'var(--color-warning-texte)' },
};

/** Une place de parking dessinée avec une porte est un box — la règle de l'API (`niveaux._teinte`),
 *  pour une zone qu'elle n'a pas encore vue. */
export const teinteDuLot = (nature: string | undefined, portes: number): string =>
	nature === 'parking' && portes ? 'box' : (nature ?? 'lot');

export function teinteDe(teinte: string): Teinte {
	const { fond, trait, voile } = TEINTES_PLAN[teinte] ?? TEINTES_PLAN.commune;
	if (!voile) return { fond, trait };
	return { fond: `color-mix(in srgb, ${voile.teinte} ${voile.part * 100}%, ${fond})`, trait };
}

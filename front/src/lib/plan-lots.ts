//  Le plan des lots à l'écran (#3930) : ce que les deux vues tracent, écrit une fois.
//
//  Admin › Lots (`SituerResidence`) montre tous les contours, numérotés, pour qu'on les
//  rattache ; l'Espace CS (`PlanResidenceLecture`) ne montre que les bâtiments rattachés. Les
//  points viennent de l'API, prêts à tracer : ici, on ne fait que choisir la teinte.
import { onMount } from 'svelte';
import { writable } from 'svelte/store';
import { plan as planApi, type CandidatsPlan, type PlanResidence } from '#lib/api/index.ts';
import { messageErreur } from '#lib/erreurs.ts';

export type NatureForme = 'parcelle' | 'batiment' | 'libre' | 'candidate' | 'choisie';

export interface FormePlan {
	cle: string;
	nature: NatureForme;
	points: [number, number][];
	libelle?: string;
	centre?: [number, number];
	/** La forme de la ligne choisie dans la liste, mise en avant. */
	surligne?: boolean;
}

/** Les parcelles et les contours ; `libres` : aussi les contours sans bâtiment. Un contour
 *  porte son libellé (ou son numéro) s'il est notable — l'API en décide — ou `surligne`. */
export function formesDuPlan(
	plan: PlanResidence | null,
	libres: boolean,
	surligne: number | null = null,
): FormePlan[] {
	if (!plan?.situe) return [];
	const parcelles = plan.parcelles.map((p, i) => ({
		cle: `p${i}`,
		nature: 'parcelle' as const,
		points: p,
	}));
	const contours = plan.contours.flatMap((c) =>
		c.batiment_id || libres
			? [
					{
						cle: `c${c.id}`,
						nature: c.batiment_id ? ('batiment' as const) : ('libre' as const),
						points: c.points,
						centre: c.centre,
						libelle: c.notable || c.id === surligne ? c.libelle || String(c.rang) : undefined,
						surligne: c.id === surligne,
					},
				]
			: [],
	);
	return [...parcelles, ...contours];
}

/** Les parcelles autour de l'adresse, celles qu'on a cochées mises en valeur. */
export function formesDesCandidats(
	candidats: CandidatsPlan | null,
	cochees: Set<string>,
): FormePlan[] {
	return (candidats?.parcelles ?? []).map((p) => ({
		cle: p.idu,
		nature: cochees.has(p.idu) ? 'choisie' : 'candidate',
		points: p.points,
	}));
}

export interface PlanLu {
	plan: PlanResidence | null;
	chargement: boolean;
	erreur: string;
}

/** Le plan, lu au montage de l'écran : un magasin `{ plan, chargement, erreur }`. Un échec
 *  rend le message (`repli`), jamais une absence prise pour une réponse. Un écran qui modifie
 *  le plan y écrit la réponse du serveur (`ecrire`). */
export function planLuAuMontage(repli: string) {
	const lu = writable<PlanLu>({ plan: null, chargement: true, erreur: '' });
	onMount(async () => {
		try {
			lu.set({ plan: await planApi.lire(), chargement: false, erreur: '' });
		} catch (e) {
			lu.set({ plan: null, chargement: false, erreur: messageErreur(e, repli) });
		}
	});
	return {
		subscribe: lu.subscribe,
		ecrire: (plan: PlanResidence) => lu.update((etat) => ({ ...etat, plan })),
	};
}

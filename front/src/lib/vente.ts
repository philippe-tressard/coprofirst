/**
 * La saisie d'une vente de lots (#4129) : ce que l'écran tient, et ce qui part au serveur.
 * Aucune règle ici : le serveur dit ce que la vente change et ce qui l'empêche.
 */
import {
	fiches,
	type CoproprietaireDuLot,
	type DevenirVendeur,
	type LigneRecherche,
	type LotAVendre,
	type SaisieVente,
} from '#lib/api/index.ts';

/** Les comptes parmi lesquels se choisit un acheteur : la recherche des Fiches. */
export const comptesDuSite = async (): Promise<LigneRecherche[]> =>
	(await fiches.rechercher({ objet: 'personnes' })).lignes.filter((l) => !l.sans_compte);

/** Un acheteur en cours de saisie. `cle` le suit quand la liste change. */
export interface AcheteurEnSaisie {
	cle: number;
	compteId: number | null;
	/** Le compte retenu, tel qu'il s'affiche. */
	compteNom: string;
	compteDetail: string;
	nom: string;
	prenom: string;
}

export const acheteurVide = (cle: number): AcheteurEnSaisie => ({
	cle,
	compteId: null,
	compteNom: '',
	compteDetail: '',
	nom: '',
	prenom: '',
});

export const estRempli = (a: AcheteurEnSaisie): boolean => a.compteId !== null || !!a.nom.trim();

export const nomDe = (a: AcheteurEnSaisie): string =>
	a.compteNom || [a.prenom.trim(), a.nom.trim()].filter(Boolean).join(' ');

/** Les copropriétaires des lots retenus, chacun une fois. */
export function vendeursPossibles(lots: LotAVendre[], retenus: Set<number>) {
	const vus = new Map<number, CoproprietaireDuLot>();
	for (const c of lots.filter((l) => retenus.has(l.id)).flatMap((l) => l.coproprietaires)) {
		//  Copropriétaire d'un seul de ces lots suffit à ce qu'il soit proposé comme vendeur.
		const pourAutrui = c.pour_autrui && (vus.get(c.compte_id)?.pour_autrui ?? true);
		vus.set(c.compte_id, { ...c, pour_autrui: pourAutrui });
	}
	return [...vus.values()];
}

export const cleBadge = (b: { type_acces: string; objet_id: number }): string =>
	`${b.type_acces}-${b.objet_id}`;

/** Ce que les réponses de l'écran deviennent. `null` : il manque de quoi demander l'aperçu. */
export function saisieDe(e: {
	lotIds: Set<number>;
	dateVente: string;
	vendeurIds: number[];
	acheteurs: AcheteurEnSaisie[];
	bailleur: number | null;
	devenirs: Record<number, string>;
	badges: Record<string, string>;
	acces: Record<number, string>;
}): SaisieVente | null {
	const remplis = e.acheteurs.filter(estRempli);
	if (!e.lotIds.size || !e.dateVente || !remplis.length) return null;
	const rang = remplis.findIndex((a) => a.cle === e.bailleur);
	return {
		lot_ids: [...e.lotIds],
		date_vente: e.dateVente,
		vendeur_ids: e.vendeurIds,
		acheteurs: remplis.map((a) => ({
			compte_id: a.compteId,
			nom: a.compteId === null ? a.nom.trim() : null,
			prenom: a.compteId === null ? a.prenom.trim() || null : null,
		})),
		bailleur: rang === -1 ? null : rang,
		devenirs: e.vendeurIds
			//  « parti » est la réponse par défaut du serveur : la taire évite un aperçu de plus.
			.filter((id) => e.devenirs[id] && e.devenirs[id] !== 'parti')
			.map((id) => ({ compte_id: id, devenir: e.devenirs[id] as DevenirVendeur })),
		badges: Object.entries(e.badges)
			.filter(([, reponse]) => reponse)
			.map(([cle, reponse]) => {
				const [type, id] = cle.split('-');
				return {
					type_acces: type as 'vigik' | 'telecommande',
					objet_id: Number(id),
					rendu: reponse === 'oui',
				};
			}),
		acces: Object.entries(e.acces)
			.filter(([, reponse]) => reponse)
			.map(([id, reponse]) => ({ lien_id: Number(id), fin: reponse === 'oui' })),
	};
}

/**
 * Ce que le formulaire d'un accès PROPOSE au conseil : qui, quel lot, quelles portes.
 *
 * Sorti de `BadgesCopropriete` le 23/12/2026 (#3958) : les locataires des baux y ont
 * ajouté une cinquième liste, et l'écran n'a rien à savoir de leur provenance. La saisie
 * elle-même vit dans `#lib/saisie-acces`.
 */

import {
	acces as accesApi,
	admin as adminApi,
	bailleur as bailApi,
	prestataires as prestatairesApi,
	type Bail,
	type ChoixAcces,
	type LotPourBadge,
} from '#lib/api/index.ts';
import { comparerParNom } from '#lib/noms.ts';

/** À qui l'on remet un objet : un compte, une entreprise du carnet. */
export interface Detenteurs {
	/** Les comptes. Le CLASSEMENT par porteur ne les lit plus : il vient du serveur
	 *  (`porteur_rang`, #2522). */
	porteurs: { id: number; affiche: string; actif: boolean }[];
	/** Les prestataires du carnet, pour le badge du ménage ou de l'ascensoriste (18/12/2026). */
	prestataires: { id: number; nom: string; archivee: boolean }[];
}

export interface PropositionsAcces extends Detenteurs {
	/** Les baux : leurs locataires, inscrits ou non, peuvent avoir le badge en main (#3958). */
	baux: Bail[];
	lots: LotPourBadge[];
	/** Ce que chaque type d'accès a le droit d'ouvrir, par clé de type (15/09/2026) : un vigik
	 *  la copropriété, un bâtiment ou un portillon ; une télécommande, les portails. La liste
	 *  vient du SERVEUR, qui l'oppose aussi aux deux gestes d'écriture : ici elle ne fait que
	 *  proposer. */
	choixAcces: Record<string, ChoixAcces>;
}

export const propositionsVides = (): PropositionsAcces => ({
	porteurs: [],
	baux: [],
	lots: [],
	prestataires: [],
	choixAcces: {},
});

/** Les comptes et les entreprises — ceux d'un badge, d'une clé ou d'un matériel (#4362). */
export async function chargerDetenteurs(): Promise<Detenteurs> {
	const [comptes, prestataires] = await Promise.all([
		adminApi.utilisateurs(),
		prestatairesApi.list(),
	]);
	return {
		porteurs: comptes
			.sort(comparerParNom)
			.map((u) => ({ id: u.id, affiche: u.nom_affiche, actif: u.actif })),
		prestataires: prestataires.map((p) => ({ id: p.id, nom: p.nom, archivee: p.archivee })),
	};
}

/** Toutes les listes, ensemble : une liste qui se remplit après le premier rendu ferait
 *  clignoter le sélecteur. Propage l'échec, que l'écran affiche. */
export async function chargerPropositions(): Promise<PropositionsAcces> {
	const [detenteurs, choixAcces, lots, baux] = await Promise.all([
		chargerDetenteurs(),
		accesApi.choixAcces(),
		accesApi.lotsImports(),
		bailApi.bauxDuConseil(),
	]);
	return { ...detenteurs, baux, lots, choixAcces };
}

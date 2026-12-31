/*
 *  Un nœud d'arborescence témoin, tel que `GET /perimetres` le rend : les specs
 *  qui ouvrent Admin › Périmètres ne posent que ce qui les distingue.
 */
import { MEMBRE_CS } from './aides';
import type { Perimetre } from '../src/lib/perimetres';

/** L'administrateur, seul public d'Admin › Périmètres. */
export const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

export function noeud(
	champs: Partial<Perimetre> & Pick<Perimetre, 'id' | 'code' | 'libelle'>,
): Perimetre {
	return {
		parent: null,
		libelle_court: champs.libelle,
		description: '',
		icone: null,
		batiment_id: null,
		batiment_libelle: null,
		profondeur: 0,
		niveau: 1,
		niveaux_libres: 2,
		hauteur: 0,
		ordre: 0,
		actif: true,
		portee_globale: false,
		concerne_tous: false,
		selectionnable: true,
		privatif: false,
		hors_copropriete: false,
		utilise: false,
		nb_descendants: 0,
		dupliquable: false,
		copiable: false,
		deplacements: [],
		acces_fixes: [],
		par_defaut: false,
		...champs,
	};
}

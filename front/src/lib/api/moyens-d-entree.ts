//  Garder ou retirer ce qui ouvre le compte sans mot de passe, après une réinitialisation —
//  `routers/auth_moyens.py`. Les deux listes se lisent par `passkeys` et `identites`.
import { api } from './client';
import type { User } from './types';

export interface MoyenDEntree {
	genre: 'passkey' | 'identite';
	id: number;
}

export const moyensDEntree = {
	/**  Une réponse par moyen du compte ; le compte relu revient. */
	repondre: (corps: { mot_de_passe: string; garder: MoyenDEntree[]; retirer: MoyenDEntree[] }) =>
		api.post<User>('/auth/moyens-d-entree/revue', corps),
};

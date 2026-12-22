//  Les passkeys de la personne connectée, et l'entrée par passkey (#3775) —
//  `routers/auth_passkeys.py`. Une passkey S'AJOUTE au mot de passe, qui reste valable.
//  Les deux gestes de l'appareil (créer, présenter) vivent dans `#lib/passkeys.ts` ; ici,
//  ce qui part au serveur et ce qui en revient.
import { api } from './client';
import type { User } from './types';
import type { OptionsPasskey, ReponsePasskey } from '#lib/passkeys.ts';

/**  Une passkey du compte — jamais sa clé. */
export interface Passkey {
	id: number;
	nom: string;
	cree_le: string;
	/**  La dernière connexion par elle — `null` tant qu'elle n'a pas servi. */
	utilisee_le: string | null;
}

export const passkeys = {
	lister: () => api.get<Passkey[]>('/auth/passkeys'),
	/**  Le défi d'un ajout : le mot de passe est redemandé, la session ne suffit pas. */
	defiAjout: (mot_de_passe: string) =>
		api.post<OptionsPasskey>('/auth/passkeys/defi', { mot_de_passe }),
	ajouter: (corps: { nom: string; reponse: ReponsePasskey }) =>
		api.post<Passkey>('/auth/passkeys', corps),
	/**  Retirer ferme les autres sessions du compte. */
	retirer: (id: number) => api.delete(`/auth/passkeys/${id}`),
	defiConnexion: () => api.post<OptionsPasskey>('/auth/passkeys/connexion/defi'),
	entrer: (reponse: ReponsePasskey) => api.post<User>('/auth/passkeys/connexion', { reponse }),
	/**  L'appareil perdu d'un administrateur qui doit présenter sa passkey (lot 1b) : un lien
	 *  part à l'adresse du compte, sur la preuve du mot de passe. */
	demanderSecours: (email: string, mot_de_passe: string) =>
		api.post('/auth/passkeys/secours', { email, mot_de_passe }),
	/**  Le lien servi : les passkeys du compte sont retirées, ses sessions fermées. */
	servirSecours: (jeton: string) => api.post('/auth/passkeys/secours/servir', { jeton }),
};

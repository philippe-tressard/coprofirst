//  Google et Apple : entrer, lier son compte, voir et retirer ses liens (#3775, lot 2) —
//  `routers/auth_identites.py`. L'aller-retour du navigateur vit dans `#lib/identites.ts` ;
//  ici, ce qui part au serveur et ce qui en revient.
import { api } from './client';
import type { User } from './types';

/**  Un fournisseur que CETTE installation sert — la liste est vide sans réglage. */
export interface FournisseurIdentite {
	code: string;
	nom: string;
}

/**  Où naviguer, et le secret que l'onglet garde jusqu'au retour. */
export interface DepartIdentite {
	adresse: string;
	navigateur: string;
}

/**  Ce que l'onglet rapporte du fournisseur. */
export interface RetourIdentite {
	etat: string;
	code: string;
	navigateur: string;
}

/**  La session est ouverte (`utilisateur`), ou aucun compte n'est lié (`inscription`). */
export interface EntreeIdentite {
	fournisseur: string;
	utilisateur: User | null;
	/**  Le jeton que l'inscription présente à la place d'un mot de passe. */
	inscription: string | null;
	email: string;
}

/**  Un compte Google ou Apple lié au mien. */
export interface IdentiteLiee {
	id: number;
	fournisseur: string;
	nom: string;
	cree_le: string;
	utilisee_le: string | null;
}

export const identites = {
	fournisseurs: () => api.get<FournisseurIdentite[]>('/auth/identites/fournisseurs'),
	partirPourEntrer: (fournisseur: string) =>
		api.post<DepartIdentite>('/auth/identites/connexion/depart', { fournisseur }),
	entrer: (retour: RetourIdentite) => api.post<EntreeIdentite>('/auth/identites/connexion', retour),
	/**  Lier redemande le mot de passe : la session ne suffit pas. */
	partirPourLier: (fournisseur: string, mot_de_passe: string) =>
		api.post<DepartIdentite>('/auth/identites/liaison/depart', { fournisseur, mot_de_passe }),
	lier: (retour: RetourIdentite) => api.post<IdentiteLiee>('/auth/identites/liaison', retour),
	lister: () => api.get<IdentiteLiee[]>('/auth/identites'),
	/**  Retirer ferme les autres sessions du compte. */
	retirer: (id: number) => api.delete(`/auth/identites/${id}`),
};

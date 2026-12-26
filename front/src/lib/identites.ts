/**
 * L'aller-retour chez Google ou Apple, côté navigateur (#3775, lot 2).
 *
 * L'écran quitte le site pour la page du fournisseur, qui rend la personne à l'adresse de
 * l'installation ; celle-ci la renvoie à `/auth/retour-identite`, le code dans le FRAGMENT.
 * Entre les deux, l'onglet garde ce qui prouve que le retour est bien le sien — le secret
 * tiré au départ —, et où l'on allait. `sessionStorage` : cet onglet seul, et rien n'y
 * reste après usage.
 */
import type { DepartIdentite, RetourIdentite } from '#lib/api/identites.ts';

export type UsageIdentite = 'connexion' | 'liaison';

/**  L'aller en cours, gardé par l'onglet. */
interface Aller {
	navigateur: string;
	usage: UsageIdentite;
	/**  La chaîne de requête de la mire (`?next=…`), pour finir où l'on allait. */
	recherche: string;
}

/**  L'identité prouvée qui attend la fin de l'inscription. */
export interface InscriptionProuvee {
	jeton: string;
	navigateur: string;
	/**  « Google » ou « Apple ». */
	nom: string;
	email: string;
}

const CLE_ALLER = 'identite-aller';
const CLE_INSCRIPTION = 'identite-inscription';

//  Un stockage refusé (navigation très restreinte) ne casse pas l'écran : le retour se lit
//  alors comme celui d'un autre onglet, et l'écran propose de recommencer.
function garder(cle: string, valeur: object): void {
	try {
		sessionStorage.setItem(cle, JSON.stringify(valeur));
	} catch {
		/* voir au-dessus */
	}
}

function lire<T>(cle: string): T | null {
	try {
		return JSON.parse(sessionStorage.getItem(cle) ?? 'null') as T | null;
	} catch {
		return null;
	}
}

function oublier(cle: string): void {
	try {
		sessionStorage.removeItem(cle);
	} catch {
		/* voir au-dessus */
	}
}

/**  Quitte le site pour la page du fournisseur. */
export function partir(depart: DepartIdentite, usage: UsageIdentite): void {
	const aller: Aller = {
		navigateur: depart.navigateur,
		usage,
		recherche: usage === 'connexion' ? window.location.search : '',
	};
	garder(CLE_ALLER, aller);
	window.location.assign(depart.adresse);
}

/**
 * Ce que le fournisseur a rendu à CET onglet, ou `null` : la personne a renoncé, ou l'aller
 * n'est pas parti d'ici. Le code quitte aussitôt la barre d'adresse et l'historique.
 */
export function lireRetour(): { retour: RetourIdentite | null; usage: UsageIdentite } {
	const recu = new URLSearchParams(window.location.hash.slice(1));
	const aller = lire<Aller>(CLE_ALLER);
	oublier(CLE_ALLER);
	window.history.replaceState(
		window.history.state,
		'',
		window.location.pathname + (aller?.recherche ?? ''),
	);
	const etat = recu.get('etat');
	const code = recu.get('code');
	return {
		usage: aller?.usage ?? 'connexion',
		retour: aller && etat && code ? { etat, code, navigateur: aller.navigateur } : null,
	};
}

export const garderInscription = (prouvee: InscriptionProuvee): void =>
	garder(CLE_INSCRIPTION, prouvee);
export const lireInscription = (): InscriptionProuvee | null =>
	lire<InscriptionProuvee>(CLE_INSCRIPTION);
export const oublierInscription = (): void => oublier(CLE_INSCRIPTION);

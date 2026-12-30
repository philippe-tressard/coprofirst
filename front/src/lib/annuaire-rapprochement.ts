/**
 * **Rapprocher un membre de l'annuaire d'un inscrit et de son logement** — à
 * partir du nom saisi dans sa fiche, en le DEMANDANT au serveur : l'inscrit par
 * le prénom ET le NOM (#4368), le logement par le NOM.
 *
 * ## 🔴 La règle a quitté le front (#2522, 05/11/2026)
 *
 * Ce module portait `inscritParNom` et `localisationParNom` : le nom saisi liait
 * la fiche à un inscrit et la localisait par le registre importé — l'appartement
 * l'emportant sur la cave et le parking. Le serveur ne le savait pas : l'app iOS,
 * qui ne recopie aucune règle du site, enregistrait un membre sans lien ni
 * logement, et la page chargeait trois listes (inscrits, lots, registre — l'une
 * des routes les plus lentes) pour un rapprochement fait dans le navigateur.
 *
 * La règle vit dans `utils/annuaire.rapprochement` ; le `PUT` l'applique à ce
 * qu'il reçoit, et l'écran la DEMANDE ici pour la montrer dès la frappe.
 */
import { annuaireAdmin, type Rapprochement } from '#lib/api/index.ts';

/** Le nom le plus court qui vaille une question — le serveur n'en cherche pas plus court. */
const NOM_MIN = 2;

/** Ce qu'une fiche donne à rapprocher — `CarteMembre` en porte davantage. */
interface FicheSaisie {
	prenom: string;
	nom: string;
	user_id: number | null;
}

/** Le champ qu'on vient de saisir : le prénom ne dit rien du logement. */
export type ChampDuNom = 'prenom' | 'nom';

/**
 * Une question à chaque frappe, dont seule la DERNIÈRE réponse compte : la réponse
 * lente à « Ber » ne doit pas écraser celle de « Bernard ».
 *
 * 🔴 Un lien trouvé en chemin se retire à la frappe suivante, AVANT la question :
 * « Jean » désigne quelqu'un d'autre que « Jean-Pierre », et le `PUT` garde le lien
 * qu'on lui envoie. Un lien enregistré, lui, ne bouge pas : seul « Délier » l'ôte.
 *
 * `null` : pas de réponse à appliquer — nom trop court, réponse dépassée, ou
 * échec. ⚠️ Un échec ne se dit pas ici, et c'est voulu : le `PUT` refait le
 * rapprochement côté serveur, donc rien ne se perd — un toast à chaque lettre,
 * en revanche, couvrirait l'écran.
 */
export function rapprochementParNom(localiser: boolean) {
	let derniere = 0;
	//  Un NOM saisi attend encore son logement : la question du prénom, partie avant la
	//  réponse, le demande à sa place.
	let logementAttendu = false;
	const trouves = new Set<number>();
	return async (fiche: FicheSaisie, champ: ChampDuNom): Promise<Rapprochement | null> => {
		const numero = ++derniere;
		if (fiche.user_id !== null && trouves.has(fiche.user_id)) fiche.user_id = null;
		if (champ === 'nom') logementAttendu = localiser;
		if (fiche.nom.trim().length < NOM_MIN) return null;
		try {
			const trouve = await annuaireAdmin.rapprocher(fiche.nom, fiche.prenom, logementAttendu);
			if (numero !== derniere) return null;
			logementAttendu = false;
			if (trouve.user_id !== null) trouves.add(trouve.user_id);
			return trouve;
		} catch {
			return null;
		}
	};
}

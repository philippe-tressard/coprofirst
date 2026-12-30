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
import { annuaireAdmin } from '#lib/api/index.ts';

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
 * Le rapprochement d'une liste de fiches (`localiser` : elles ont un logement, le
 * conseil seulement — le syndic n'habite pas ici).
 *
 * `surSaisie` pose dans la fiche ce que le serveur trouve, et rend vrai si elle a
 * changé. Une question à chaque frappe, dont seule la DERNIÈRE réponse compte : la
 * réponse lente à « Ber » ne doit pas écraser celle de « Bernard ».
 *
 * 🔴 La fiche est modifiée EN PLACE : la liste est clée par l'objet, un objet neuf
 * recréerait la carte et le champ perdrait le focus en pleine frappe.
 *
 * 🔴 Un lien trouvé en chemin se retire à la frappe suivante, AVANT la question :
 * « Jean » désigne quelqu'un d'autre que « Jean-Baptiste », et le `PUT` garde le lien
 * qu'on lui envoie. Un lien ENREGISTRÉ ne bouge pas (`enregistre`, après un envoi
 * réussi) : seul « Délier » l'ôte.
 *
 * ⚠️ Un échec ne se dit pas ici, et c'est voulu : le `PUT` refait le rapprochement
 * côté serveur, donc rien ne se perd — un toast à chaque lettre, en revanche,
 * couvrirait l'écran.
 */
export function rapprochementParNom(localiser: boolean) {
	let derniere = 0;
	//  Les fiches dont le lien vient de la frappe, pas encore enregistré.
	let trouvees = new WeakSet<FicheSaisie>();
	//  Celles dont le NOM saisi attend son logement : la question du prénom, partie avant
	//  la réponse, le demande à sa place.
	const aLoger = new WeakSet<FicheSaisie>();

	async function surSaisie(fiche: FicheSaisie, champ: ChampDuNom): Promise<boolean> {
		const numero = ++derniere;
		if (trouvees.delete(fiche)) fiche.user_id = null;
		if (champ === 'nom' && localiser) aLoger.add(fiche);
		if (fiche.nom.trim().length < NOM_MIN) return false;
		try {
			const { user_id, ...logement } = await annuaireAdmin.rapprocher(
				fiche.nom,
				fiche.prenom,
				aLoger.has(fiche),
			);
			if (numero !== derniere) return false;
			aLoger.delete(fiche);
			if (logement.batiment_id !== null || logement.etage !== null) Object.assign(fiche, logement);
			if (user_id !== null && fiche.user_id === null) {
				fiche.user_id = user_id;
				trouvees.add(fiche);
			}
			return true;
		} catch {
			return false;
		}
	}

	return { surSaisie, enregistre: () => void (trouvees = new WeakSet()) };
}

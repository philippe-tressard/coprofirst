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
import { attendreAuPlus } from '#lib/attente-bornee.ts';

/** Le nom le plus court qui vaille une question — le serveur n'en cherche pas plus court. */
const NOM_MIN = 2;

/** Le lien d'une fiche à un inscrit, tel que l'écran le tient (#4386). */
export interface LienInscrit {
	/** L'inscrit rapproché de ce membre, ou `null` s'il n'en a pas. */
	user_id: number | null;
	/** « Prénom NOM » de cet inscrit : la fiche peut en porter un autre. */
	inscrit_nom_affiche: string | null;
	/** « Délier » : le serveur ne cherche pas d'inscrit à l'enregistrement. */
	lien_retire: boolean;
	/** La fiche liée est devenue celle d'un autre — jugé par le SERVEUR. */
	lien_a_revoir: boolean;
	/** Le conseil a choisi de garder ce lien, ici ou à un enregistrement passé. */
	lien_garde: boolean;
}

/** Ce que le serveur rend du lien d'un membre. */
export type LienServi = Pick<LienInscrit, 'user_id' | 'inscrit_nom_affiche' | 'lien_a_revoir'>;

export const SANS_LIEN: LienInscrit = {
	user_id: null,
	inscrit_nom_affiche: null,
	lien_retire: false,
	lien_a_revoir: false,
	lien_garde: false,
};

/** Le lien d'un membre LU au chargement : un écart déjà enregistré ne se redemande pas. */
export const lienServi = (m: LienServi): LienInscrit => ({
	...lienEnregistre(m, SANS_LIEN),
	lien_garde: m.lien_a_revoir ?? false,
});

/**
 *  Le lien que le `PUT` vient d'enregistrer ; ce que le conseil a décidé en l'envoyant reste.
 *  « Délier » attend la fin de l'envoi (#4408) : la réponse décrit donc le lien affiché.
 */
export const lienEnregistre = (
	m: LienServi,
	{ lien_retire, lien_garde }: Pick<LienInscrit, 'lien_retire' | 'lien_garde'>,
): LienInscrit => ({
	user_id: m.user_id ?? null,
	inscrit_nom_affiche: m.inscrit_nom_affiche ?? null,
	lien_a_revoir: m.lien_a_revoir ?? false,
	lien_retire,
	lien_garde,
});

/** Ce qu'une fiche donne à rapprocher — `CarteMembre` en porte davantage. */
interface FicheSaisie extends LienInscrit {
	prenom: string;
	nom: string;
}

/** Le champ qu'on vient de saisir : le prénom ne dit rien du logement. */
export type ChampDuNom = 'prenom' | 'nom';

/**
 * Le rapprochement d'une liste de fiches (`localiser` : elles ont un logement, le
 * conseil seulement — le syndic n'habite pas ici).
 *
 * `surSaisie` pose dans la fiche ce que le serveur trouve, et rend vrai si elle a
 * changé. Une question à chaque frappe, dont seule la DERNIÈRE réponse compte, fiche par
 * fiche : la réponse lente à « Ber » ne doit pas écraser celle de « Bernard », et une
 * frappe ailleurs ne doit pas l'écarter. `reponses` attend celles qui sont en route, sans
 * retenir l'enregistrement si le serveur ne répond plus : lui aussi rend `lien_a_revoir`.
 *
 * 🔴 La fiche est modifiée EN PLACE : la liste est clée par l'objet, un objet neuf
 * recréerait la carte et le champ perdrait le focus en pleine frappe.
 *
 * 🔴 Un lien trouvé en chemin se retire à la frappe suivante, AVANT la question :
 * « Jean » désigne quelqu'un d'autre que « Jean-Baptiste », et le `PUT` garde le lien
 * qu'on lui envoie. Un lien ENREGISTRÉ ne bouge pas (`enregistre`, après un envoi
 * réussi) : seul « Délier » l'ôte. Si la fiche devient celle d'un autre, elle le
 * garde — `lien_a_revoir` le dit, et l'écran le fait confirmer (#4386).
 *
 * « Délier » vaut pour le nom affiché : retapé, il se cherche de nouveau, et l'écran
 * montre qui il trouve. C'est ainsi qu'une fiche change de personne.
 *
 * ⚠️ Un échec ne se dit pas ici, et c'est voulu : le `PUT` refait le rapprochement
 * côté serveur, donc rien ne se perd — un toast à chaque lettre, en revanche,
 * couvrirait l'écran.
 */
export function rapprochementParNom(localiser: boolean) {
	const derniere = new WeakMap<FicheSaisie, number>();
	const enRoute = new Set<Promise<unknown>>();
	//  Les fiches dont le lien vient de la frappe, pas encore enregistré.
	let trouvees = new WeakSet<FicheSaisie>();
	//  Celles dont le NOM saisi attend son logement : la question du prénom, partie avant
	//  la réponse, le demande à sa place.
	const aLoger = new WeakSet<FicheSaisie>();

	function surSaisie(fiche: FicheSaisie, champ: ChampDuNom): Promise<boolean> {
		const question = demander(fiche, champ);
		enRoute.add(question);
		return question.finally(() => enRoute.delete(question));
	}

	async function demander(fiche: FicheSaisie, champ: ChampDuNom): Promise<boolean> {
		const numero = (derniere.get(fiche) ?? 0) + 1;
		derniere.set(fiche, numero);
		if (trouvees.delete(fiche)) Object.assign(fiche, SANS_LIEN);
		fiche.lien_retire = fiche.lien_garde = false;
		if (champ === 'nom' && localiser) aLoger.add(fiche);
		if (fiche.nom.trim().length < NOM_MIN) return false;
		try {
			const { user_id, inscrit_nom_affiche, lien_a_revoir, ...logement } =
				await annuaireAdmin.rapprocher(fiche.nom, fiche.prenom, aLoger.has(fiche), fiche.user_id);
			if (numero !== derniere.get(fiche)) return false;
			aLoger.delete(fiche);
			fiche.lien_a_revoir = lien_a_revoir;
			if (logement.batiment_id !== null || logement.etage !== null) Object.assign(fiche, logement);
			if (user_id !== null && fiche.user_id === null) {
				Object.assign(fiche, { user_id, inscrit_nom_affiche });
				trouvees.add(fiche);
			}
			return true;
		} catch {
			return false;
		}
	}

	return {
		surSaisie,
		reponses: () => attendreAuPlus<unknown>(Promise.all(enRoute), null),
		enregistre: () => void (trouvees = new WeakSet()),
	};
}

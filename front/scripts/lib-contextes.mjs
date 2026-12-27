/**
 * **Les clés à contexte**, jugées (#3382) : la règle de `check-catalogue.mjs` sur
 * `catalogue-contextes.mjs`. Le contexte se lit par `#lib/i18n/contexte`, la seule écriture
 * du motif. PUR.
 */
import { contexteDe, sansContexte } from '../src/lib/i18n/contexte.ts';

/**
 * Les fautes des clés à contexte.
 * @param emplois  `[{ fichier, cle, ou }]` — les clés littérales et celles des appels
 *                 dynamiques déclarés, avec leur fichier
 * @param declarees  `{ 'Titre|rubrique': { raison, fichiers } }`
 * @param reunion  le catalogue anglais, clé française → anglais
 */
/** Le contexte du singulier d'un nom invariable : `$tn('{n} mois|singulier', '{n} mois', n)`. */
export const SINGULIER = 'singulier';

/**
 * Les noms que le français n'accorde pas (« 1 mois », « 3 mois ») et qui finissent une clé à
 * nombre — derrière eux, une fin, une ponctuation ou une parenthèse : « {n} avis retenus »
 * s'accorde par son participe, et sa paire `$tn` existe déjà. `{libelle}` est un intitulé mis
 * en valeur (`PhraseBalisee`), jamais un nombre : « {libelle} accès, … » (#4203).
 */
const INVARIABLES =
	/\{(?!libelle\})(\w+)\} (?:avis|mois|fois|prix|choix|cas|temps|pays|poids|devis|refus|accès)(?=$|[).,;:])/;

/**
 * Un nom invariable en français et accordé en anglais (#3333) — deux fautes :
 * - la traduction porte un « (s) » que la clé française n'a pas (« {n} mois » → « {n} month(s) ») ;
 * - elle est au pluriel (« ({n} avis) » → « ({n} reviews) », « 1 reviews ») sans la forme
 *   `|singulier` de la même clé.
 * La forme juste : `$tn('{n} mois|singulier', '{n} mois', n)`, chaque forme traduite. PUR.
 */
export function pluriels(reunion) {
	const fautes = [];
	for (const [fr, en] of Object.entries(reunion)) {
		if (contexteDe(fr)) continue;
		const marque = /\{\w+\}/.test(fr) && /\(s\)/.test(en) && !/\((?:s|x|e|es)\)/.test(fr);
		const m = INVARIABLES.exec(fr);
		const sansSingulier =
			m && new RegExp(`\\{${m[1]}\\} \\S+s\\b`).test(en) && !(`${fr}|${SINGULIER}` in reunion);
		if (marque || sansSingulier)
			fautes.push(`« ${fr} » → « ${en} » : nom invariable — $tn('…|singulier', '…', n)`);
	}
	return fautes;
}

export function fautesDesContextes({ emplois, declarees, reunion }) {
	const fautes = [];
	for (const cle of Object.keys(declarees))
		if (!contexteDe(cle)) fautes.push(`CLES_A_CONTEXTE : « ${cle} » n'a pas de contexte`);
	for (const { fichier, cle, ou } of emplois) {
		if (!contexteDe(cle)) continue;
		const d = declarees[cle];
		if (!d) fautes.push(`${ou} : « ${cle} » — clé à contexte non déclarée (CLES_A_CONTEXTE)`);
		else if (!d.fichiers.includes(fichier))
			fautes.push(`${ou} : « ${cle} » sert hors des fichiers déclarés (${d.fichiers.join(', ')})`);
	}
	for (const [cle, { fichiers }] of Object.entries(declarees)) {
		const nue = sansContexte(cle);
		for (const fichier of fichiers) {
			const ici = emplois.filter((e) => e.fichier === fichier);
			if (!ici.some((e) => e.cle === cle))
				fautes.push(`CLES_A_CONTEXTE : « ${cle} » ne sert plus dans ${fichier}`);
			//  `|singulier` : le nom invariable du français (« {n} mois », #3333). La clé nue
			//  est le PLURIEL du même `$tn` : elle sert à côté, et c'est voulu.
			if (contexteDe(cle) === SINGULIER) {
				if (!ici.some((e) => e.cle === nue))
					fautes.push(`CLES_A_CONTEXTE : « ${cle} » sans son pluriel « ${nue} » dans ${fichier}`);
				continue;
			}
			for (const e of ici.filter((x) => x.cle === nue))
				fautes.push(`${e.ou} : « ${nue} » nue, là où « ${cle} » est déclarée`);
		}
		if (cle in reunion && nue in reunion && reunion[cle] === reunion[nue])
			fautes.push(
				`« ${cle} » se traduit comme « ${nue} » (« ${reunion[nue]} ») : contexte inutile`,
			);
	}
	return fautes;
}

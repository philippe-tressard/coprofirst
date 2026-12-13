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

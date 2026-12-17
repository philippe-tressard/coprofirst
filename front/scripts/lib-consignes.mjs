// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * lib-consignes.mjs — les décisions de `check-consignes.mjs`, PURES (#3452) : ce qu'une
 * consigne recopie de ce que le dépôt déclare. Le contrôle lit les sources de vérité et
 * les fichiers de consigne ; ce module dit ce qui s'écarte, dans les mots du contrôle,
 * et son `--selftest` l'éprouve (`check-consignes.selftest.mjs`).
 *
 * Module IMPORTÉ : il ne lit ni fichier ni `process.argv`.
 */
import { valeurNombre } from './lib-nombres-fr.mjs';

/**
 * Ce fichier ÉNUMÈRE-t-il la liste, ou se contente-t-il d'en parler ?
 *
 * 🔴 La nuance décide de tout, et deux faux positifs l'ont montrée en écrivant ce
 * contrôle : « tâches planifiées » attrapait le tableau des CRONS de CLAUDE.md —
 * autre notion, l'ordonnanceur vit dans le process de l'API, les crons sur l'hôte —
 * et le seul mot « APScheduler » attrapait la phrase qui dit d'aller lire la skill.
 *
 * Le critère est donc **deux éléments ou plus** : citer un job pour l'expliquer est
 * légitime, en aligner deux est une table, et une table se périme. Un déclencheur
 * trop large ne rend pas un contrôle plus strict — il le rend faux, et un contrôle
 * faux finit désarmé.
 */
export const enumere = (texte, attendus) => attendus.filter((x) => texte.includes(x)).length >= 2;

/**
 * Les TABLES et blocs de code d'un fichier Markdown — l'unité qui se périme.
 *
 * 🔴 L'unité examinée n'est pas le fichier. `infra-rpi` portait une table de trois
 * crons sur quatre, et citait le quatrième trente lignes plus haut dans une autre
 * phrase : un contrôle qui lit tout le fichier l'y trouve et déclare la table
 * complète. Il mesure alors la présence d'un mot, là où la question est la
 * complétude d'une table.
 *
 * ⚠️ C'est aussi ce qui autorise une consigne à DIRE quelque chose d'utile sur un
 * élément — « c'est `health_check` qui alerte » — sans être accusée de recopier la
 * liste. Une phrase n'est pas une table, et seule la table se périme.
 */
export const tableauxEtBlocs = (texte) =>
	[...texte.matchAll(/```[\s\S]*?```|(?:^\|.*\|$\n?)+/gm)].map((m) => m[0]);

/**
 * Les PARAGRAPHES d'un fichier — pour une énumération écrite en prose.
 *
 * 🔴 Lu sur le fichier entier, le déclencheur des exceptions XSS rougissait sur
 * un `import Icon from '#lib/components/Icon.svelte'` d'exemple, parce que le mot
 * « exception » figurait trois cents lignes plus loin. C'est arrivé le 23/09/2026,
 * quand `svelte-patterns` a remplacé sa liste par un renvoi : le contrôle punissait
 * exactement le geste qu'il recommande (claude-config#122). Une liste d'exceptions
 * tient dans un paragraphe ; un paragraphe qui en nomme une sans l'autre est bien
 * le défaut visé.
 */
export const paragraphes = (texte) => texte.split(/\r?\n[ \t]*\r?\n/);

/**
 * 3. Une notion : chaque portion de consigne qui en parle (`declencheur`) nomme-t-elle
 * TOUS ses éléments (`attendus`, lus à la source) ? `concernes` compte les portions qui
 * en parlent — le cas zéro d'une notion qu'une consigne doit porter.
 */
export function ecartsNotion(notion, attendus, textes) {
	const ecarts = [];
	let concernes = 0;
	for (const { relatif, texte } of textes) {
		//  Une notion peut restreindre ce qu'on lit — une TABLE plutôt que tout le
		//  fichier. Par défaut, le fichier entier.
		for (const portion of notion.portions ? notion.portions(texte) : [texte]) {
			if (!notion.declencheur(portion, attendus)) continue;
			concernes++;
			const absents = attendus.filter((x) => !portion.includes(x));
			if (absents.length) {
				ecarts.push(
					`${relatif} — parle de « ${notion.nom} » sans nommer : ${absents.join(', ')}\n` +
						`      attendu (lu dans ${notion.ou}) : ${attendus.join(', ')}\n` +
						`      pourquoi : ${notion.pourquoi}\n` +
						`      → renvoyer à la source plutôt que de la recopier`,
				);
			}
		}
	}
	return { concernes, ecarts };
}

/**
 * 4. Un NOMBRE recopié (#1541) : un compte d'au moins la moitié du réel, juste ou faux,
 * près du mot ou sur la ligne du renvoi. Un nombre plus petit raconte un changement.
 */
export function ecartsNombre(notion, compte, textes) {
	const ecarts = [];
	const seuil = Math.ceil(compte / 2);
	for (const { relatif, texte } of textes) {
		const lus = [];
		const [adjacent, ligneDuRenvoi] = notion.motifs;
		for (const m of texte.matchAll(adjacent)) lus.push([m[1], m[0]]);
		for (const ligne of texte.matchAll(ligneDuRenvoi)) {
			for (const m of ligne[0].matchAll(notion.dansLaLigne)) lus.push([m[1], ligne[0].trim()]);
		}
		for (const [nombre, contexte] of lus) {
			if ((valeurNombre(nombre) ?? 0) < seuil) continue;
			ecarts.push(
				`${relatif} — recopie le nombre de « ${notion.nom} » : « ${contexte.slice(0, 90)} »\n` +
					`      le code en compte ${compte} (${notion.ou}) — juste ou faux, ce nombre se périme\n` +
					`      → dire où se lit la liste, sans son compte (\`standards/13\` §1, #1541)`,
			);
		}
	}
	return ecarts;
}

/** 5. Les FORMULATIONS périmées (#2908, #2934) : chaque phrase fautive, à sa ligne. */
export function ecartsFormulations(textes, formulations) {
	const ecarts = [];
	for (const { relatif, texte } of textes) {
		for (const { motif, vrai } of formulations) {
			for (const m of texte.matchAll(motif)) {
				const ligne = texte.slice(0, m.index).split('\n').length;
				ecarts.push(
					`${relatif}:${ligne} — formulation périmée : « ${m[0].slice(0, 80)} »\n      ce qui est vrai : ${vrai}`,
				);
			}
		}
	}
	return ecarts;
}

#!/usr/bin/env node
/**
 *  Un état ne s'efface pas par l'OPACITÉ quand il porte du texte (#4040,
 *  25/12/2026).
 *
 *  `opacity` atténue le calque entier : chaque texte de l'élément perd du
 *  contraste, badges compris, quels que soient les jetons qu'il emploie —
 *  `lint:palette-sombre`, qui juge les jetons, ne voit rien. À 0,4, le nom d'une
 *  ligne d'import ignorée tombait à 2,6:1. Le défaut est revenu trois fois : les
 *  cartes archivées (#2296), un lot vacant (#4036), puis sept écrans d'un coup.
 *
 *  La forme : le FOND retire l'élément (`--color-neutre-fond`, sans ombre — le
 *  patron de `.carte-liste.attenue`), et un mot dit l'état.
 *
 *  Il refuse toute déclaration `opacity` strictement entre 0 et 1, ou calculée,
 *  dans une feuille ou un `<style>`, sauf :
 *  - un sélecteur dont chaque branche porte `:disabled` ;
 *  - l'étape d'une animation (`@keyframes`) ;
 *  - une règle nommée dans `check-opacite-texte.regles.mjs`, en EXEMPTS (avec sa
 *    raison) ou en DETTE (avec son ticket, sous un plafond qui ne fait que baisser).
 *
 *  Ce qu'il ne voit pas : une encre à demi transparente (`color-mix` avec
 *  `transparent`), et une opacité posée par un attribut du balisage.
 *
 *  Lancer : node scripts/check-opacite-texte.mjs [--selftest]
 */
import { readFileSync } from 'node:fs';
import { blocsStyle, decouperDeclarations, reglesCss } from './lib-analyse-styles.mjs';
import { fichiersSources, plancherAtteint, rejouerAttendus } from './lib-source-unique.mjs';
import { DETTE, EXEMPTS, PLAFOND_DETTE } from './check-opacite-texte.regles.mjs';

const ETAPE = /^(?:from|to|[\d.]+%)(?:\s*,\s*(?:from|to|[\d.]+%))*$/;

/** Vrai si chaque branche du sélecteur vise un contrôle `:disabled` — `:not(:disabled)` n'en est pas un. */
const desactive = (selecteur) =>
	selecteur
		.replace(/:not\([^)]*\)/g, '')
		.split(',')
		.every((s) => s.includes(':disabled'));

/** 0 et 1 sont des états francs ; tout le reste atténue, y compris une valeur calculée. */
const partielle = (valeur) => {
	const m = valeur.replace(/\s*!important$/, '').match(/^([\d.]+)(%?)$/);
	if (!m) return !['inherit', 'initial', 'unset', 'revert'].includes(valeur);
	const v = Number(m[1]) / (m[2] ? 100 : 1);
	return v > 0 && v < 1;
};

/** Les sélecteurs d'une source qui posent une opacité partielle. PURE. */
export function attenuations(source, chemin) {
	const css = chemin.endsWith('.svelte')
		? blocsStyle(source)
				.map((b) => b.contenu)
				.join('\n')
		: source;
	return reglesCss(css)
		.map(([tete, corps]) => [tete.replace(/\s+/g, ' ').trim(), corps])
		.filter(([tete]) => !ETAPE.test(tete) && !desactive(tete))
		.filter(([, corps]) =>
			decouperDeclarations(corps).some((d) => d.propriete === 'opacity' && partielle(d.valeur)),
		)
		.map(([tete]) => `${chemin}::${tete}`);
}

/** Les écarts d'un relevé face aux deux tables. PURE. */
export function ecarts(releve, { exempts, dette, plafond }) {
	const vus = new Set(releve);
	const connues = [...Object.keys(exempts), ...Object.keys(dette)];
	return [
		...[...vus].filter((r) => !connues.includes(r)).map((r) => `non déclarée : ${r}`),
		...connues.filter((r) => !vus.has(r)).map((r) => `ne sert plus, à retirer : ${r}`),
		...Object.keys(dette)
			.filter((r) => r in exempts)
			.map((r) => `à la fois exempte et en dette : ${r}`),
		...(Object.keys(dette).length === plafond
			? []
			: [`dette : ${Object.keys(dette).length} entrée(s) pour un plafond de ${plafond}`]),
	];
}

if (process.argv.includes('--selftest')) {
	const f = (css) => attenuations(css, 'a.css').map((r) => r.split('::')[1]);
	const tables = { exempts: { x: 'r' }, dette: { y: '#1' }, plafond: 1 };
	process.exitCode = rejouerAttendus([
		['une opacité partielle est relevée', f('.lue { opacity: 0.7; }'), ['.lue']],
		['en pourcentage aussi', f('.lue { opacity: 70%; }'), ['.lue']],
		['avec !important aussi', f('.lue { opacity: .7 !important; }'), ['.lue']],
		['une valeur calculée aussi', f('.lue { opacity: var(--voile); }'), ['.lue']],
		['dans un @media aussi', f('@media print { .a { opacity: .5; } }'), ['.a']],
		['un sélecteur sur deux lignes se lit', f('.a,\n.b { opacity: .5; }'), ['.a, .b']],
		['0 et 1 ne comptent pas', f('.a { opacity: 0; } .b { opacity: 1; }'), []],
		['fill-opacity ne compte pas', f('.a { fill-opacity: .5; }'), []],
		['une transition d’opacité ne compte pas', f('.a { transition: opacity .2s; }'), []],
		['un commentaire ne compte pas', f('/* .a { opacity: .5; } */'), []],
		['`:disabled` est exempt', f('.a:disabled, .b:disabled { opacity: .5; }'), []],
		['une branche active ne l’est pas', f('.a:disabled, .b { opacity: .5; }'), ['.a:disabled, .b']],
		[
			'`:not(:disabled)` ne l’est pas',
			f('.a:not(:disabled) { opacity: .5; }'),
			['.a:not(:disabled)'],
		],
		[
			'une classe « disabled » non plus',
			f('.carte-disabled { opacity: .5; }'),
			['.carte-disabled'],
		],
		['l’étape d’une animation est exempte', f('@keyframes k { 0%, 50% { opacity: .5; } }'), []],
		[
			'un composant : son <style> seul',
			attenuations('<p>opacity: .5</p>\n<style>\n.a { opacity: .5; }\n</style>', 'A.svelte'),
			['A.svelte::.a'],
		],
		['tables d’accord', ecarts(['x', 'y'], tables), []],
		['une règle neuve est refusée', ecarts(['x', 'y', 'z'], tables), ['non déclarée : z']],
		['une entrée morte est refusée', ecarts(['y'], tables), ['ne sert plus, à retirer : x']],
		[
			'une dette corrigée fait baisser le plafond',
			ecarts(['x'], { ...tables, dette: {} }),
			['dette : 0 entrée(s) pour un plafond de 1'],
		],
	]);
} else {
	const fichiers = fichiersSources('src', ['.css', '.svelte']);
	const releve = fichiers.flatMap((f) => attenuations(readFileSync(f, 'utf8'), f));
	const constats = ecarts(releve, { exempts: EXEMPTS, dette: DETTE, plafond: PLAFOND_DETTE });
	if (!plancherAtteint('lint:opacite-texte', fichiers.length, 200)) process.exitCode = 1;
	else if (constats.length) {
		console.error(`\n✗ ${constats.length} écart(s) sur les opacités partielles :`);
		for (const c of constats) console.error(`   ${c}`);
		console.error(
			'\n  Un élément qui porte du texte se retire par son FOND (`--color-neutre-fond`, sans\n' +
				'  ombre) et son état se dit par un mot — `ux-patterns`, DROITS-ET-CHARTE.md. Un trait,\n' +
				'  un pictogramme ou un contrôle désactivé se déclare dans check-opacite-texte.regles.mjs.\n',
		);
		process.exitCode = 1;
	} else
		console.log(
			`✓ Opacités partielles : ${Object.keys(EXEMPTS).length} déclarées, ${PLAFOND_DETTE} en dette (${fichiers.length} fichiers lus).`,
		);
}

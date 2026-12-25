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
 *  Il refuse, dans une feuille, un `<style>` ou le balisage (`style="…"`, `style:…`,
 *  l'attribut `opacity` d'un SVG), les trois façons de voiler un texte (#4042) :
 *  - `opacity`, ou `filter: opacity(…)`, strictement entre 0 et 1, ou calculée ;
 *  - une encre translucide : `color` à canal alpha, ou mêlée à `transparent` ;
 *  sauf :
 *  - un sélecteur dont chaque branche porte `:disabled` ;
 *  - l'étape d'une animation (`@keyframes`) ;
 *  - une règle nommée, avec sa raison, dans `check-opacite-texte.regles.mjs`.
 *
 *  Ce qu'il ne voit pas : un jeton dont la VALEUR serait translucide, et une opacité
 *  posée par un script (`element.style`). Une raison qui cite un contraste a été mesurée
 *  à la main ; `e2e/texte-attenue.spec.ts` et `texte-secondaire.spec.ts` mesurent l'écran.
 *
 *  Lancer : node scripts/check-opacite-texte.mjs [--selftest]
 */
import { readFileSync } from 'node:fs';
import {
	balisageSeul,
	blocsStyle,
	decouperDeclarations,
	reglesCss,
} from './lib-analyse-styles.mjs';
import { fichiersSources, plancherAtteint, rejouerAttendus } from './lib-source-unique.mjs';
import { EXEMPTS } from './check-opacite-texte.regles.mjs';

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

/** Vrai si la couleur est translucide : mêlée à `transparent`, ou à canal alpha sous 1. */
const encreVoilee = (valeur) => {
	if (/\bcolor-mix\(.*\btransparent\b/.test(valeur)) return true;
	const hexa = valeur.match(/#(?:[\da-f]{3}([\da-f])|[\da-f]{6}([\da-f]{2}))\b/);
	if (hexa) return !/^f+$/.test(hexa[1] ?? hexa[2]);
	const alpha =
		valeur.match(/\/\s*([^\s/)]+)\s*\)/) ??
		valeur.match(/\b(?:rgb|hsl)a?\((?:[^,()]+,){3}([^)]+)\)/);
	return !!alpha && partielle(alpha[1].trim());
};

/** Vrai si la déclaration voile le texte de l'élément. */
const voile = ({ propriete, valeur }) => {
	if (propriete === 'opacity') return partielle(valeur);
	if (propriete === 'color') return encreVoilee(valeur);
	const filtre = propriete === 'filter' && valeur.match(/\bopacity\(\s*([^)]+?)\s*\)/);
	return !!filtre && partielle(filtre[1]);
};

/** Les attributs du balisage qui voilent : `style`, `style:…` et l'`opacity` d'un SVG. */
function attributsVoiles(source) {
	const balisage = balisageSeul(source);
	const styles = [...balisage.matchAll(/\sstyle=(?:"([^"]*)"|'([^']*)')/g)].filter((m) =>
		decouperDeclarations(m[1] ?? m[2]).some(voile),
	);
	const directives = [
		...balisage.matchAll(
			/\s(?:style:(opacity|color|filter)|(opacity))(?:\|important)?=(?:"([^"]*)"|'([^']*)'|(\{[^}]*\}|[^\s>]+))/g,
		),
	].filter((m) => {
		const [propriete, valeur] = [m[1] ?? m[2], (m[3] ?? m[4] ?? m[5]).replace(/^\{|\}$/g, '')];
		return voile({ propriete, valeur: valeur.trim().toLowerCase() });
	});
	return [...styles, ...directives].map((m) => m[0].trim());
}

/** Les règles et les attributs d'une source qui voilent un texte. PURE. */
export function attenuations(source, chemin) {
	const composant = chemin.endsWith('.svelte');
	const css = composant
		? blocsStyle(source)
				.map((b) => b.contenu)
				.join('\n')
		: source;
	const regles = reglesCss(css)
		.map(([tete, corps]) => [tete.replace(/\s+/g, ' ').trim(), corps])
		.filter(([tete]) => !ETAPE.test(tete) && !desactive(tete))
		.filter(([, corps]) => decouperDeclarations(corps).some(voile))
		.map(([tete]) => tete);
	return [...regles, ...(composant ? attributsVoiles(source) : [])].map((q) => `${chemin}::${q}`);
}

/** Les écarts d'un relevé face aux règles déclarées. PURE. */
export function ecarts(releve, exempts) {
	const vus = new Set(releve);
	return [
		...[...vus].filter((r) => !(r in exempts)).map((r) => `non déclarée : ${r}`),
		...Object.keys(exempts)
			.filter((r) => !vus.has(r))
			.map((r) => `ne sert plus, à retirer : ${r}`),
	];
}

if (process.argv.includes('--selftest')) {
	const f = (css) => attenuations(css, 'a.css').map((r) => r.split('::')[1]);
	const b = (html) => attenuations(html, 'A.svelte').map((r) => r.split('::').slice(1).join('::'));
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
		['un filtre voile autant', f('.a { filter: blur(2px) opacity(.5); }'), ['.a']],
		['un autre filtre ne voile pas', f('.a { filter: blur(2px); }'), []],
		[
			'une encre mêlée à `transparent` aussi',
			f('.a { color: color-mix(in srgb, var(--color-text) 60%, transparent); }'),
			['.a'],
		],
		['une encre à canal alpha aussi', f('.a { color: rgba(0, 0, 0, .5); }'), ['.a']],
		['à la barre oblique aussi', f('.a { color: rgb(0 0 0 / 50%); }'), ['.a']],
		['en hexadécimal aussi', f('.a { color: #00000080; } .b { color: #0008; }'), ['.a', '.b']],
		[
			'une encre pleine ne compte pas',
			f(
				'.a { color: var(--color-text); } .b { color: rgba(0, 0, 0, 1); } .c { color: #000000ff; }',
			),
			[],
		],
		[
			'un mélange de deux encres pleines non plus',
			f('.a { color: color-mix(in srgb, var(--a) 60%, var(--b)); }'),
			[],
		],
		['un fond translucide non plus', f('.a { background: rgba(0, 0, 0, .5); }'), []],
		['un attribut style est lu', b('<p style="opacity:.5">x</p>'), ['style="opacity:.5"']],
		['une directive aussi', b('<p style:opacity={v}>x</p>'), ['style:opacity={v}']],
		['l’attribut d’un SVG aussi', b('<text opacity=".5">x</text>'), ['opacity=".5"']],
		[
			'ni un état franc, ni `fill-opacity`, ni une largeur',
			b('<p style:opacity="1" style="width:{p}%"><path fill-opacity=".5" /></p>'),
			[],
		],
		['déclarée, elle passe', ecarts(['x'], { x: 'r' }), []],
		['une règle neuve est refusée', ecarts(['x', 'z'], { x: 'r' }), ['non déclarée : z']],
		['une entrée morte est refusée', ecarts([], { x: 'r' }), ['ne sert plus, à retirer : x']],
	]);
} else {
	const fichiers = fichiersSources('src', ['.css', '.svelte']);
	const releve = fichiers.flatMap((f) => attenuations(readFileSync(f, 'utf8'), f));
	const constats = ecarts(releve, EXEMPTS);
	if (!plancherAtteint('lint:opacite-texte', fichiers.length, 200)) process.exitCode = 1;
	else if (constats.length) {
		console.error(`\n✗ ${constats.length} écart(s) sur les atténuations :`);
		for (const c of constats) console.error(`   ${c}`);
		console.error(
			'\n  Un élément qui porte du texte se retire par son FOND (`--color-neutre-fond`, sans\n' +
				'  ombre) et son état se dit par un mot — `ux-patterns`, DROITS-ET-CHARTE.md. Un texte\n' +
				'  secondaire prend `--color-text-muted`, sans voile de plus. Un trait,\n' +
				'  un pictogramme ou un contrôle désactivé se déclare dans check-opacite-texte.regles.mjs.\n',
		);
		process.exitCode = 1;
	} else
		console.log(
			`✓ Atténuations : ${Object.keys(EXEMPTS).length} déclarées (${fichiers.length} fichiers lus).`,
		);
}

#!/usr/bin/env node
/**
 *  Une cellule de tableau reste une cellule : aucun `display` autre que
 *  `table-cell` ou `none` sur une classe portée par un `<td>` ou un `<th>` (#3695).
 *
 *  ## Le défaut que ce contrôle retire
 *
 *  La cellule des gestes de Badges & TC (`td.bc-gestes`) et celle de Mes lots &
 *  accès (`td.mes-acces-actions`) portaient `display: flex`, pour aligner leurs
 *  boutons. Une cellule en `flex` n'est plus une cellule : elle ne prend plus la
 *  hauteur de sa ligne, et son filet se dessine à sa propre hauteur. Rien ne se
 *  voyait tant que chaque ligne tenait sur une hauteur ; la colonne « Modifié »
 *  (v3.156.0) a fait passer des lignes sur deux, et le filet s'est brisé sous le
 *  crayon et la corbeille.
 *
 *  La forme voulue : la rangée vit DANS la cellule, `<td><div class="…-rangee">`.
 *
 *  ## Ce qu'il lit
 *
 *  Les `.svelte` de `src/` : les classes littérales de chaque `<td>` et `<th>`,
 *  puis les règles du `<style>` du même fichier dont le DERNIER sélecteur simple
 *  vise l'une d'elles (`.x`, `td.x`, `.table .x`), ou nomme `td`/`th` nu. Une
 *  règle sous `@media` compte aussi. `display: none` (une colonne masquée) et
 *  `display: table-cell` passent.
 *
 *  Lancer : node scripts/check-cellules.mjs [--selftest]
 */
import { readFileSync } from 'node:fs';
import { fichiersSources } from './lib-source-unique.mjs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { blocsStyle, reglesCss, classesDe } from './lib-analyse-styles.mjs';
import { balisesOuvrantes } from './lib-balises.mjs';

const ADMIS = new Set(['table-cell', 'none']);

/**  Les tableaux qui cessent d'ÊTRE un tableau (le `<table>` et son `<tbody>` en
 *   `block`) : leurs cellules le quittent avec lui, et aucun filet ne se brise.
 *   Fichier → raison. Une exception qui ne sert plus échoue. */
const EXCEPTIONS = {
	'src/lib/components/reporting/TableauAffaires.svelte':
		'sous 767 px, le tableau des affaires devient une pile de cartes : table, tbody et tr quittent le tableau avec les td',
};

/** Les classes littérales des `<td>` et `<th>` d'un balisage. */
export function classesDeCellules(balisage) {
	const classes = new Set();
	for (const nom of ['td', 'th']) {
		for (const { balise } of balisesOuvrantes(balisage, nom)) {
			for (const c of classesDe(balise)) classes.add(c);
		}
	}
	return classes;
}

/** Le dernier sélecteur simple d'un sélecteur (`.table .x:hover` → `.x:hover`). */
function dernierSimple(selecteur) {
	const parts = selecteur.trim().split(/\s*[\s>+~]\s*/);
	return parts[parts.length - 1] ?? '';
}

/** Vise-t-il une cellule ? — `td`, `th`, ou l'une des classes relevées. */
function viseUneCellule(simple, classes) {
	const sans = simple.replace(/:global\(([^)]*)\)/g, '$1').replace(/::?[a-z-]+(\([^)]*\))?/g, '');
	if (/^t[dh](?![\w-])/.test(sans)) return true;
	for (const [, c] of sans.matchAll(/\.([\w-]+)/g)) if (classes.has(c)) return true;
	return false;
}

/** Les fautes d'un fichier `.svelte` : `[sélecteur, valeur]`. */
export function fautes(source) {
	const propre = neutraliserCommentaires(source);
	const classes = classesDeCellules(propre.replace(/<style[\s\S]*?<\/style>/g, ''));
	const trouvees = [];
	for (const { contenu: style } of blocsStyle(propre)) {
		for (const [selecteurs, corps] of reglesCss(style)) {
			const m = /(?:^|;)\s*display\s*:\s*([^;!]+)/.exec(corps);
			if (!m) continue;
			const valeur = m[1].trim();
			if (ADMIS.has(valeur)) continue;
			for (const sel of selecteurs.split(',')) {
				if (viseUneCellule(dernierSimple(sel), classes)) trouvees.push([sel.trim(), valeur]);
			}
		}
	}
	return trouvees;
}

const CAS = [
	//  Le défaut de #3695 — un `=>` dans un attribut ne coupe pas la lecture.
	[
		'<td on:click={() => x} class="bc-gestes"></td><style>.bc-gestes { display: flex; gap: 0.3rem; }</style>',
		1,
	],
	['<th class="a"></th><style>.t .a { display: grid; }</style>', 1],
	['<td></td><style>td { display: block; }</style>', 1],
	[
		'<td class="x"></td><style>@media (max-width: 600px) { td.x { display: inline-flex; } }</style>',
		1,
	],
	//  La forme voulue : la rangée dans la cellule.
	['<td class="g"><div class="g-rangee"></div></td><style>.g-rangee { display: flex; }</style>', 0],
	//  Une colonne masquée, une cellule rétablie.
	['<td class="m"></td><style>.m { display: none; }</style>', 0],
	['<td class="m"></td><style>.m { display: table-cell; }</style>', 0],
	//  La même classe sur un descendant de la cellule n'est pas la cellule.
	['<td class="c"></td><style>.c span { display: flex; }</style>', 0],
	//  Un commentaire qui cite la forme refusée.
	['<td class="c"></td><style>/* .c { display: flex; } */ .c { color: red; }</style>', 0],
];

function selftest() {
	let ko = 0;
	for (const [src, attendu] of CAS) {
		const n = fautes(src).length;
		if (n !== attendu) {
			console.error(`✗ autotest : ${n} faute(s) au lieu de ${attendu} pour ${src}`);
			ko = 1;
		}
	}
	if (!ko) console.log(`✓ autotest de lint:cellules (${CAS.length} cas).`);
	return ko;
}

function principal() {
	const fichiers = fichiersSources('src', ['.svelte']);
	//  Cas zéro (standards/04 §2) : aucun fichier lu n'est pas « aucune faute ».
	if (!fichiers.length) {
		console.error('✗ Aucun fichier lu sous src : contrôle INCONNU.');
		return 1;
	}
	const releve = [];
	const servies = new Set();
	for (const f of fichiers) {
		const trouvees = fautes(readFileSync(f, 'utf8'));
		if (f in EXCEPTIONS) {
			if (trouvees.length) servies.add(f);
			continue;
		}
		for (const [sel, val] of trouvees) releve.push(`${f} : ${sel} { display: ${val} }`);
	}
	const mortes = Object.keys(EXCEPTIONS).filter((f) => !servies.has(f));
	if (mortes.length) {
		console.error(`✗ Exception(s) qui ne servent plus — les retirer : ${mortes.join(', ')}`);
		return 1;
	}
	if (releve.length) {
		console.error(
			`\n✗ ${releve.length} cellule(s) de tableau sorties du tableau par leur display :`,
		);
		for (const l of releve) console.error(`   ${l}`);
		console.error(
			'\n  Laisser la cellule en table-cell et mettre la rangée dans un <div> à l’intérieur (`<td><div class="…-rangee">`).\n',
		);
		return 1;
	}
	console.log(
		`✓ Cellules de tableau : aucune sortie du tableau par son display (${fichiers.length} fichiers lus).`,
	);
	return 0;
}

process.exit(process.argv.includes('--selftest') ? selftest() : principal());

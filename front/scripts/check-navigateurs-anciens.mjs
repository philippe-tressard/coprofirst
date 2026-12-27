#!/usr/bin/env node
/**
 * Garde-fou : le bundle client ne porte aucune SYNTAXE plus récente que le plancher (#4191).
 *
 * ## Pourquoi (27/12/2026)
 *
 * Un résident sur iPad n'ouvrait plus le site : « Le site n'a pas pu s'afficher », à chaque
 * essai. Une regex `(?<=\S)` était entrée le 13/12/2026 dans un module que le squelette racine
 * importe. Safari ne connaît le lookbehind que depuis la 16.4 ; avant, ce n'est pas une regex
 * qui échoue, c'est une erreur de SYNTAXE : le module entier est refusé, donc le squelette et
 * la page d'erreur, et SvelteKit remplace tout par `error.html`. Le serveur répond 200, la CI
 * joue un WebKit récent : rien ne le voyait.
 *
 * ## Ce qui est mesuré
 *
 * L'ARTEFACT, pas `src/` : une dépendance peut apporter la même faute. La cible de construction
 * (`CIBLES`, `vite.config.ts`) récrit la syntaxe trop récente, sauf un lookbehind, qu'aucun outil
 * ne sait récrire (esbuild le passe en `new RegExp()`, qui échoue à l'exécution).
 * Chaque fichier est écrit deux fois par esbuild : sans cible, puis pour le plancher. Un texte
 * identique dit que rien n'a dû être récrit ; une différence nomme la syntaxe en trop.
 *
 * ## Ce que ce contrôle ne prouve PAS
 *
 *  - une MÉTHODE absente (`Array.prototype.at`, `Object.hasOwn`, `findLast`) : ce n'est pas de la
 *    syntaxe. `#lib/compat-navigateurs` pose ces trois-là (`e2e/navigateur-ancien.spec.ts`) ;
 *  - une regex bâtie d'une CHAÎNE (`new RegExp('(?<=…)')`) : `marked` en porte une, sous `try`,
 *    et s'en passe si elle est refusée.
 *
 * Usage : npm run build && npm run lint:navigateurs-anciens   (exit 1 si violation)
 *         node scripts/check-navigateurs-anciens.mjs --selftest
 */
import { existsSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { transform } from 'esbuild';
import { autotest, lanceDirectement } from './lib-autotest.mjs';
import { buildDeCetteSource, CODE_INCONNU } from './lib-build-a-jour.mjs';
import { fichiersSources } from './lib-source-unique.mjs';

const RACINE = fileURLToPath(new URL('..', import.meta.url));
const CLIENT = join(RACINE, 'build', 'client');

/** Le plus ancien navigateur servi : le Safari de `CIBLES` (`vite.config.ts`), iPadOS 14.5. */
export const PLANCHER = 'safari14.1';

/** Les lignes que le plancher oblige à récrire — vide : le fichier s'y lit tel quel. PURE. */
export async function lignesTropRecentes(code) {
	const ecrire = async (target) =>
		(await transform(code, { target, format: 'esm', logLevel: 'silent' })).code.split('\n');
	const [libre, plancher] = await Promise.all([ecrire('esnext'), ecrire(PLANCHER)]);
	const admises = new Set(plancher);
	const fautes = libre.filter((l) => !admises.has(l));
	//  Un ajout seul (une aide injectée en tête) est une récriture aussi.
	if (!fautes.length && libre.length !== plancher.length) return ['(aide injectée par esbuild)'];
	return fautes;
}

async function selftest() {
	const { verifier, fin } = autotest('lint:navigateurs-anciens');
	const compte = async (code) => (await lignesTropRecentes(code)).length;
	//  🔴 La regex du 13/12/2026, puis sa forme corrigée.
	verifier('lookbehind positif → refusé', 1, await compte('const m = /(?<=\\S)\\|([a-z]+)$/;'));
	verifier('lookbehind négatif → refusé', 1, await compte('const m = /(?<!a)b/;'));
	verifier('groupe capturé → admis', 0, await compte('const m = /(\\S)\\|([a-z]+)$/;'));
	verifier('lookahead et groupe nommé → admis', 0, await compte('const m = /(?<n>a)(?!b)/;'));
	verifier(
		'bloc statique de classe (Safari 16.4) → refusé',
		true,
		(await compte('class A { static { f(); } }')) > 0,
	);
	verifier(
		'méthode privée (Safari 15.0, le moteur de Svelte) → refusée',
		true,
		(await compte('class A { #m() {} n() { this.#m(); } }')) > 0,
	);
	verifier('`??=` et `?.` → admis', 0, await compte('a ??= b?.c;'));
	verifier('lookbehind en chaîne → hors de portée', 0, await compte("RegExp('(?<=a)b');"));
	verifier('cité en commentaire → admis', 0, await compte('// (?<=a)\nconst a = 1;'));
	fin();
}

async function mesurer() {
	const index = join(RACINE, 'build', 'index.js');
	const fichiers = existsSync(CLIENT) ? fichiersSources(CLIENT, ['.js']) : [];
	if (!fichiers.length) {
		console.error(
			`\nINCONNU : aucun fichier lu sous ${relative(RACINE, CLIENT)} — lancer \`npm run build\`.\n`,
		);
		return CODE_INCONNU;
	}
	if (!buildDeCetteSource(index, 'lint:navigateurs-anciens')) return CODE_INCONNU;

	const releves = await Promise.all(
		fichiers.map(async (f) => ({
			nom: relative(RACINE, f),
			lignes: await lignesTropRecentes(readFileSync(f, 'utf8')),
		})),
	);
	const fautifs = releves.filter((r) => r.lignes.length);
	if (fautifs.length) {
		console.error(`\n✗ ${fautifs.length} fichier(s) illisibles avant ${PLANCHER} :\n`);
		for (const { nom, lignes } of fautifs) {
			console.error(`  ${nom}`);
			for (const l of lignes.slice(0, 3)) console.error(`      ${l.trim().slice(0, 160)}`);
		}
		console.error(
			`\n  Un navigateur ancien refuse le module ENTIER : si le squelette en dépend, tout le` +
				`\n  site est remplacé par « Le site n'a pas pu s'afficher » (#4191).` +
				`\n  Un lookbehind \`(?<=…)\` se récrit par un groupe capturé. Pour une autre syntaxe,` +
				`\n  venue d'une dépendance, voir \`CIBLES\` dans vite.config.ts.\n`,
		);
		return 1;
	}
	console.log(`✓ ${fichiers.length} fichiers du bundle se lisent dès ${PLANCHER}.`);
	return 0;
}

if (lanceDirectement(import.meta.url)) {
	if (process.argv.includes('--selftest')) await selftest();
	else process.exit(await mesurer());
}

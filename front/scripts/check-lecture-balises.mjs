#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **une balise Svelte se lit par `lib-balises`, pas par `[^>]*>`.**
 *
 * ## Le défaut (#3445, 13/12/2026)
 *
 * `lint:workflow` et `lint:seuil-listes` isolaient une balise par
 * `/<Balise\b([^>]*)>/`. Depuis que la traduction enveloppe les options d'une
 * liste (`options={X.map((o) => ({ ...o, label: $t(o.label) }))}`, #3300), la
 * capture s'arrêtait au `>` de `=>` : le premier annonçait trois rangées sur
 * cinq, le second ne jugeait plus deux pastilles déroulantes sur trois. Les deux
 * étaient verts. C'était la cinquième fois dans ce dépôt (`lib-balises`, en-tête ;
 * `standards/04` §48).
 *
 * ## Ce qu'il vérifie
 *
 * Le nombre de lignes de CODE (les commentaires ne comptent pas : ils citent le
 * motif pour l'interdire) des scripts de `front/scripts` qui écrivent `[^>]*`.
 * Tous ne lisent pas une balise Svelte — un `<option>` sans expression, une
 * page HTML — mais rien ne les distingue sans les relire un par un.
 *
 * ## Un PLAFOND, et il ne fait que baisser
 *
 * Le même que `check-charte-valeurs` : il empêche d'en AJOUTER, et il échoue
 * aussi quand le compte passe DESSOUS — le plafond se baisse alors dans le même
 * lot, sinon la marge regagnée serait reprise sans un mot par le suivant. Un
 * script qui migre vers `balisesOuvrantes` (#1145) le fait descendre.
 *
 * Lancer : node scripts/check-lecture-balises.mjs [--selftest]
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const ICI = dirname(fileURLToPath(import.meta.url));

/** Le compte du 13/12/2026, après #3445 (62), #3451 (61), puis `lib-blocs-script` (58, #3573), puis
 *  `blocsStyle` adossé à `BLOC_STYLE` (57, #3575) — il ne fait que baisser. */
export const PLAFOND = 57;

/** Cas zéro : `front/scripts` portait 239 scripts `.mjs` le 13/12/2026. */
const SCRIPTS_MINIMUM = 150;

const MOTIF = '[^>]*';

/** Les lignes de CODE d'une source qui écrivent le motif. PURE. */
export function lignesFautives(source) {
	return source
		.split('\n')
		.map((texte, i) => ({ texte, ligne: i + 1 }))
		.filter(({ texte }) => texte.includes(MOTIF) && !/^\s*(\/\/|\*|\/\*)/.test(texte));
}

function scripts(dir) {
	const sortie = [];
	for (const nom of readdirSync(dir)) {
		const chemin = join(dir, nom);
		if (statSync(chemin).isDirectory()) sortie.push(...scripts(chemin));
		else if (/\.(mjs|cjs|js)$/.test(nom)) sortie.push(chemin);
	}
	return sortie;
}

function selftest() {
	let echecs = 0;
	for (const [nom, source, attendu] of [
		['motif dans une expression régulière → compté', 'const re = /<X\\b([^>]*)>/g;', 1],
		['motif cité en commentaire // → ignoré', '\t//  jamais `[^>]*>` : voir lib-balises', 0],
		['motif cité dans un bloc de doc → ignoré', ' * l’ancienne lecture `[^>]*>`', 0],
		['lecture par balisesOuvrantes → rien', "balisesOuvrantes(source, 'X')", 0],
	]) {
		const obtenu = lignesFautives(source).length;
		const ok = obtenu === attendu;
		echecs += ok ? 0 : 1;
		console.log(`${ok ? 'PASS' : 'ÉCHEC'}  ${nom} → ${obtenu}`);
	}
	console.log(echecs ? `== ${echecs} ÉCHEC(S) ==` : '== TOUS OK ==');
	return echecs ? 1 : 0;
}

if (process.argv.includes('--selftest')) process.exit(selftest());

const CE_FICHIER = fileURLToPath(import.meta.url);
const lus = scripts(ICI).filter((f) => f !== CE_FICHIER);
if (lus.length < SCRIPTS_MINIMUM) {
	console.error(
		`✗ Cas zéro : ${lus.length} script(s) lu(s) dans front/scripts, ${SCRIPTS_MINIMUM} attendus ` +
			'au minimum — la portée a bougé. Ne pas lire ceci comme un succès.',
	);
	process.exit(1);
}

const fautes = lus.flatMap((f) =>
	lignesFautives(readFileSync(f, 'utf8')).map(
		({ ligne }) => `${relative(ICI, f).split(sep).join('/')}:${ligne}`,
	),
);

if (fautes.length > PLAFOND) {
	console.error(
		`✗ ${fautes.length} ligne(s) de code écrivent \`${MOTIF}\` dans front/scripts, plafond ${PLAFOND}.\n` +
			'  Une balise Svelte se lit par `balisesOuvrantes` (scripts/lib-balises.mjs) : un `=>` ou\n' +
			'  un `>` dans un attribut coupe le motif, et le contrôle devient vert par cécité (#3445).\n',
	);
	console.error(fautes.map((f) => `  ${f}`).join('\n'));
	process.exit(1);
}
if (fautes.length < PLAFOND) {
	console.error(
		`✗ ${fautes.length} ligne(s) écrivent \`${MOTIF}\`, sous le plafond de ${PLAFOND} : ` +
			`baisser PLAFOND à ${fautes.length} dans ce lot (check-lecture-balises.mjs).`,
	);
	process.exit(1);
}
console.log(
	`✓ Lecture des balises : ${lus.length} script(s) lu(s), ${fautes.length} ligne(s) \`${MOTIF}\` ` +
		`— au plafond, qui ne fait que baisser.`,
);

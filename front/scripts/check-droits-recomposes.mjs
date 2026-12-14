#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Un écran DEMANDE un droit, il ne le recompose pas.
 *
 * ## Pourquoi ce contrôle (#1041, audit du 19/09/2026)
 *
 * `#lib/stores/auth.ts` et les gestes SERVIS avec chaque objet (`peut_*`) sont la
 * source déclarée de « qui peut quoi » côté écran — `#lib/droits.ts` l'était aussi,
 * jusqu'à ce que son dernier droit, le crayon d'une affaire, soit servi
 * (`peut_corriger`, #2633). Les écrans la recomposaient quand même — **vingt-deux fois**,
 * de quatre façons :
 *
 * | Forme | Ce qu'elle dit |
 * |---|---|
 * | `$estModerateur \|\| $isAdmin` | une **tautologie** : `estModerateur` inclut déjà `admin` (`auth.ts`). Celui qui l'écrit ne connaît pas la définition de ce qu'il appelle |
 * | `['propriétaire','conseil_syndical','admin'].includes(r)` | la cascade littérale, écrite deux fois à l'identique |
 * | `objet.auteur_id === userId` | le droit d'éditer réécrit à la main, sans le « saisi pour » ni l'admin |
 * | `userRoles(u).includes('admin')` | `aRole(u, 'admin')` existe et prend un `User` |
 *
 * 🔴 **Aucune n'était fausse au moment où elle a été écrite.** C'est le motif :
 * elles deviennent fausses le jour où la règle centrale apprend quelque chose, et
 * ce jour-là rien ne les signale. La plus dangereuse est la troisième — une
 * comparaison d'`auteur_id` oublie le champ « saisi pour », donc elle fait
 * disparaître le crayon d'un résident pour qui le conseil a déposé un ticket.
 *
 * ⚠️ **Le front n'est jamais le gardien d'un droit** : le serveur tranche, et
 * `test_autorisation.py` le vérifie. Mais l'écran doit dire **la même chose** que
 * lui, ni plus (un bouton qui finit en 403), ni moins (une capacité introuvable).
 * C'est ce que ce contrôle tient.
 *
 * ## Ce qu'il ne regarde PAS
 *
 * Les deux fichiers qui DÉFINISSENT ces règles — `stores/auth.ts` et `roles.ts`.
 * Ils ont le droit d'écrire la cascade : c'est leur travail, et c'est
 * même tout leur contenu.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join, sep } from 'node:path';
import { globSync } from 'node:fs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { plancherAtteint } from './lib-source-unique.mjs';

const ICI = dirname(fileURLToPath(import.meta.url));
const SRC = join(ICI, '..', 'src');

/** Les fichiers qui DÉFINISSENT les droits — la cascade y est chez elle. */
const SOURCES = ['lib/stores/auth.ts', 'lib/roles.ts'];

/**
 * Chaque forme interdite, avec ce qu'il faut appeler à la place.
 *
 * ⚠️ Le motif décrit la NOTION, pas l'écriture déjà rencontrée (`standards/04`
 * §40) : les deux ordres de l'alternative, et n'importe quel nom de variable.
 */
const FORMES = [
	{
		nom: 'tautologie « CS ou admin »',
		//  Les DEUX écritures de la même chose : l'alternative, et sa négation par
		//  De Morgan (`!estModerateur && !isAdmin`). Ne chercher que la première aurait laissé
		//  passer la moitié des cas — un motif décrit la NOTION, pas la forme sous
		//  laquelle on l'a rencontrée d'abord (`standards/04` §40).
		motif:
			/\$?\bestModerateur\b\s*\|\|\s*\$?\bisAdmin\b|\$?\bisAdmin\b\s*\|\|\s*\$?\bestModerateur\b|!\s*\$?\bestModerateur\b\s*&&\s*!\s*\$?\bisAdmin\b|!\s*\$?\bisAdmin\b\s*&&\s*!\s*\$?\bestModerateur\b/,
		remede:
			"`estModerateur` inclut déjà `admin` (stores/auth.ts) — écrire `$estModerateur` seul. L'alternative " +
			"révèle que la définition du store n'est pas connue de l'écran.",
	},
	{
		nom: 'cascade de rôles écrite en clair',
		motif: /\[[^\]]*'(?:propriétaire|conseil_syndical|résident)'[^\]]*\]\s*\.includes/,
		remede:
			'appeler un store dérivé (`$isProprioOuCS`, `$estModerateur`…) ou `aRole(user, …)` de ' +
			'`stores/auth.ts`. Une liste de rôles recopiée dérive de sa jumelle.',
	},
	{
		//  Le MODÉRATEUR (conseil syndical ou administration) est servi par l'API
		//  (`UserRead.est_moderateur`, `auth/deps.est_moderateur`, #2633) : l'app iOS
		//  lit le même champ. Le rôle CS SEUL (un style de rangée, un libellé) n'est
		//  pas cette question, et passe.
		nom: 'modérateur recomposé depuis les rôles',
		motif: /aRole\([^)]*'conseil_syndical'[^)]*'admin'|aRole\([^)]*'admin'[^)]*'conseil_syndical'/,
		remede:
			'lire le champ servi : `$estModerateur` pour le compte courant, `utilisateur.est_moderateur` ' +
			'pour un `User` (#2633). Le site et l’app iOS lisent la même réponse.',
	},
	{
		nom: 'appartenance recomposée sur `auteur_id`',
		motif: /\.auteur_id\s*===/,
		remede:
			'lire le geste servi avec l’objet (`peut_*` — le crayon : `peut_corriger`). Une comparaison ' +
			'directe oublie le champ « saisi pour » : le crayon disparaît pour le résident ' +
			'au nom de qui le conseil a déposé la demande.',
	},
	{
		nom: '`userRoles(...).includes(...)`',
		motif: /userRoles\([^)]*\)\s*\.includes/,
		remede: '`aRole(utilisateur, …)` prend un `User` et fait exactement cela.',
	},
];

function fichiersAnalyses() {
	return globSync('**/*.{svelte,ts}', { cwd: SRC })
		.map((p) => p.split(sep).join('/'))
		.filter((p) => !SOURCES.includes(p));
}

//  Auto-test : chaque forme doit reconnaître son cas fautif ET laisser passer le
//  cas sain. Un motif qui n'attrape plus rien passerait au vert en silence.
const CAS = [
	['{#if $estModerateur || $isAdmin}', 'tautologie « CS ou admin »'],
	['{#if $isAdmin || $estModerateur}', 'tautologie « CS ou admin »'],
	['if (!$estModerateur && !$isAdmin) return;', 'tautologie « CS ou admin »'],
	['if (!$isAdmin && !$estModerateur) return;', 'tautologie « CS ou admin »'],
	[
		"roles.some((r) => ['propriétaire', 'conseil_syndical', 'admin'].includes(r))",
		'cascade de rôles écrite en clair',
	],
	[
		"visible: (u) => aRole(u, 'conseil_syndical', 'admin'),",
		'modérateur recomposé depuis les rôles',
	],
	["aRole($u, 'admin', 'conseil_syndical')", 'modérateur recomposé depuis les rôles'],
	['{#if idee.auteur_id === currentUserId}', 'appartenance recomposée sur `auteur_id`'],
	["userRoles(u).includes('admin')", '`userRoles(...).includes(...)`'],
];
const SAINS = [
	'{#if $estModerateur}',
	'ticket.peut_corriger ?? false',
	"aRole(u, 'admin')",
	"class:row-cs={aRole(u, 'conseil_syndical')}",
];

let autotestOk = true;
for (const [source, attendu] of CAS) {
	const vue = FORMES.find((f) => f.motif.test(source));
	if (vue?.nom !== attendu) {
		console.error(`✗ Auto-test : « ${source} » devrait être vu comme « ${attendu} ».`);
		autotestOk = false;
	}
}
for (const source of SAINS) {
	const vue = FORMES.find((f) => f.motif.test(source));
	if (vue) {
		console.error(`✗ Auto-test : « ${source} » est SAIN, refusé à tort par « ${vue.nom} ».`);
		autotestOk = false;
	}
}
if (!autotestOk) process.exit(2);
console.log(
	`✓ Auto-test : les ${FORMES.length} formes reconnaissent leur cas et épargnent le cas sain.`,
);

const lus = fichiersAnalyses();
if (!plancherAtteint('lint:droits', lus.length, 100)) process.exit(1);
const fautes = [];
for (const chemin of lus) {
	const source = neutraliserCommentaires(readFileSync(join(SRC, chemin), 'utf8'));
	source.split('\n').forEach((ligne, i) => {
		for (const forme of FORMES) {
			if (forme.motif.test(ligne)) {
				fautes.push({ chemin, ligne: i + 1, texte: ligne.trim().slice(0, 88), forme });
			}
		}
	});
}

if (fautes.length > 0) {
	console.error(`\n✗ ${fautes.length} droit(s) recomposé(s) dans un écran :\n`);
	for (const f of fautes) {
		console.error(`  src/${f.chemin}:${f.ligne}  [${f.forme.nom}]`);
		console.error(`      ${f.texte}`);
	}
	console.error("\nCe qu'il faut appeler à la place :");
	for (const forme of new Set(fautes.map((f) => f.forme))) {
		console.error(`  • ${forme.nom} → ${forme.remede}`);
	}
	console.error(
		"\n⚠️ Le front n'est jamais le gardien d'un droit — mais il doit dire la MÊME\n" +
			'   chose que le serveur. Plus large, il tend un bouton qui finira en 403 ;\n' +
			'   plus étroit, il rend une capacité introuvable.\n',
	);
	process.exit(1);
}

console.log(`✓ Aucun droit recomposé dans les ${fichiersAnalyses().length} écrans et composants.`);

#!/usr/bin/env node
/**
 * Garde-fou — **les tests de navigateur sont vérifiés par TypeScript, comme le code.**
 *
 * ## Pourquoi (#3446, audit du 13/12/2026)
 *
 * `npm run check` ne lisait que `src/` : les 210 fichiers de `e2e/` n'étaient vus
 * par aucun vérificateur de types. Trente-huit erreurs s'y étaient accumulées, dont
 * vingt-trois de CONTRAT : des réponses simulées qui n'avaient plus la forme que
 * l'API sert — un champ ajouté au serveur et jamais aux témoins (`etage_libelle_complet`,
 * `nature_libelle`, `registre`…), deux types importés d'un module qui ne les portait
 * plus. Un test dont le témoin diverge du contrat éprouve un écran qui n'existe pas :
 * une cellule vide passait pour un rendu.
 *
 * ## Ce qu'il fait
 *
 * `svelte-check` sur `e2e/tsconfig.json` — la configuration stricte du projet, plus
 * `/src/*` résolu pour les `import('/src/lib/…')` que le navigateur joue (le serveur
 * de développement les sert ; TypeScript les vérifie ainsi au lieu de les ignorer).
 * `svelte-check` et non `tsc` : un spec importe un `.svelte` (le `toast` de `Toast.svelte`).
 *
 * 🔴 CAS ZÉRO (`standards/04` §1) : une configuration qui ne lit plus rien rendrait
 * « 0 erreur ». Le nombre de fichiers de `e2e/` réellement inclus se compte par
 * `tsc --listFilesOnly`, après le `svelte-kit sync` du rapport ; sous `PLANCHER`, le verdict est INCONNU, jamais OK.
 * Un rapport sans bilan lisible est INCONNU de même.
 *
 * Usage : npm run check:e2e   (`--selftest` : les quatre verdicts, `verdict` étant pure)
 */
import { spawnSync } from 'node:child_process';
import { resolve, sep } from 'node:path';
import { autotest, inconnu } from './lib-autotest.mjs';
import { lignesDuRapport } from './lib-svelte-check.mjs';

const CONFIG = './e2e/tsconfig.json';
/** Fichiers de `e2e/` le 13/12/2026 : 210. Le plancher laisse retirer des specs, pas tout. */
const PLANCHER = 190;

/**
 * PURE. Le verdict d'un relevé : `inconnu` sous le plancher ou sans bilan lisible,
 * `refus` s'il reste une erreur, `ok` sinon. Éprouvée par `--selftest`.
 */
export function verdict(inclus, rapport) {
	if (inclus < PLANCHER) return { statut: 'inconnu', raison: 'plancher' };
	const bilan = /svelte-check found (\d+) errors?/.exec(rapport);
	if (!bilan) return { statut: 'inconnu', raison: 'bilan' };
	const erreurs = Number(bilan[1]);
	return erreurs > 0 ? { statut: 'refus', erreurs } : { statut: 'ok' };
}

if (process.argv.includes('--selftest')) {
	const { cas, fin } = autotest('check:e2e', verdict);
	cas(
		'210 fichiers, aucune erreur',
		{ statut: 'ok' },
		210,
		'svelte-check found 0 errors and 0 warnings',
	);
	cas(
		'une erreur de contrat',
		{ statut: 'refus', erreurs: 1 },
		210,
		'svelte-check found 1 error and 0 warnings',
	);
	cas(
		'sous le plancher : jamais OK',
		{ statut: 'inconnu', raison: 'plancher' },
		3,
		'svelte-check found 0 errors',
	);
	cas(
		'rapport sans bilan',
		{ statut: 'inconnu', raison: 'bilan' },
		210,
		'Error: Cannot find module',
	);
	fin();
}

//  Le rapport D'ABORD : `lignesDuRapport` passe `svelte-kit sync`, sans lequel la
//  configuration héritée (`.svelte-kit/tsconfig.json`) manque sur un arbre neuf et
//  `tsc` ne lirait rien — un INCONNU sans objet.
const lignes = lignesDuRapport({ tsconfig: CONFIG });

const liste = spawnSync(`npx tsc -p ${CONFIG} --listFilesOnly`, {
	encoding: 'utf8',
	shell: true,
	maxBuffer: 32 * 1024 * 1024,
});
if (liste.error) inconnu("`tsc --listFilesOnly` n'a pas pu être lancé", liste.error.message);
//  Le dossier RÉSOLU, jamais un motif sur son nom : le contrôle ne dépend pas de
//  l'emplacement du clone.
const DOSSIER = resolve('e2e') + sep;
const inclus = (liste.stdout || '')
	.split('\n')
	.filter((l) => resolve(l.trim()).startsWith(DOSSIER));
const juge = verdict(inclus.length, lignes.join('\n'));
if (juge.raison === 'plancher') {
	inconnu(
		`${inclus.length} fichier(s) de e2e/ inclus par ${CONFIG}, plancher ${PLANCHER}`,
		`${liste.stdout || ''}${liste.stderr || ''}`.slice(-400),
	);
}
if (juge.raison === 'bilan')
	inconnu('le rapport de svelte-check ne porte pas son bilan', lignes.join('\n').slice(-400));
const { erreurs } = juge;
if (juge.statut === 'refus') {
	console.error(lignes.filter((l) => l.trim()).join('\n'));
	console.error(
		`\n❌ ${erreurs} erreur(s) de types dans e2e/ (${inclus.length} fichiers lus).` +
			"\n   Un témoin simulé suit le TYPE du client (`src/lib/api`) : c'est la forme que l'API sert.\n",
	);
	process.exit(1);
}
console.log(`✓ Types des tests de navigateur : ${inclus.length} fichiers de e2e/, aucune erreur.`);

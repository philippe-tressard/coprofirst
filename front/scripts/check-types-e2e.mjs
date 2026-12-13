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
 */
import { spawnSync } from 'node:child_process';
import { resolve, sep } from 'node:path';
import { inconnu, lignesDuRapport } from './lib-svelte-check.mjs';

const CONFIG = './e2e/tsconfig.json';
/** Fichiers de `e2e/` le 13/12/2026 : 210. Le plancher laisse retirer des specs, pas tout. */
const PLANCHER = 190;

//  Le rapport D'ABORD : `lignesDuRapport` passe `svelte-kit sync`, sans lequel la
//  configuration héritée (`.svelte-kit/tsconfig.json`) manque sur un arbre neuf et
//  `tsc` ne lirait rien — un INCONNU sans objet.
const lignes = lignesDuRapport(CONFIG);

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
if (inclus.length < PLANCHER) {
	inconnu(
		`${inclus.length} fichier(s) de e2e/ inclus par ${CONFIG}, plancher ${PLANCHER}`,
		`${liste.stdout || ''}${liste.stderr || ''}`.slice(-400),
	);
}

const bilan = /svelte-check found (\d+) errors?/.exec(lignes.join('\n'));
const erreurs = Number(bilan[1]);
if (erreurs > 0) {
	console.error(lignes.filter((l) => l.trim()).join('\n'));
	console.error(
		`\n❌ ${erreurs} erreur(s) de types dans e2e/ (${inclus.length} fichiers lus).` +
			"\n   Un témoin simulé suit le TYPE du client (`src/lib/api`) : c'est la forme que l'API sert.\n",
	);
	process.exit(1);
}
console.log(`✓ Types des tests de navigateur : ${inclus.length} fichiers de e2e/, aucune erreur.`);

#!/usr/bin/env node
/**
 * Garde-fou : un intitulé de section du cadre ne s'écrit pas en dur.
 *
 * ## Le défaut (22/09/2026, signalé à l'écran)
 *
 * `ChampSaisiPour` affichait **« SAISI POUR »** alors que la table déclare
 * « Au nom de » depuis la recomposition du cadre (#1095). Deux noms pour une section,
 * dont un seul est déclaré — et c'est celui qui ne l'est pas que l'écran
 * montrait. Personne ne pouvait le voir sans ouvrir le formulaire.
 *
 * ⚠️ Écrit à part de `check-etats.mjs`, qui a franchi ses 500 lignes en
 * l'accueillant : la modularité se règle au fil de l'eau, et cette règle-ci se
 * tient seule — elle ne lit que la table et les écrans.
 *
 * Usage : npm run lint:intitules-section   (`--selftest` : son épreuve, #3452)
 */
import { readFileSync } from 'node:fs';
import { relative, join, sep } from 'node:path';

import { extraire } from './lib-lecture-source.mjs';
import { attributsEnClair } from './lib-vocabulaire.mjs';
import { balisesOuvrantes } from './lib-balises.mjs';
import { fichiersSources } from './lib-source-unique.mjs';

const RACINE = new URL('../src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const TYPES = join(RACINE, 'lib', 'entites', 'types.ts');

const LIBELLES = extraire(readFileSync(TYPES, 'utf8'), 'SECTIONS_LIBELLE', 'types.ts', {
	echec: (message) => {
		console.error(`
✗ Cas zéro : ${message}
  Ne pas lire ceci comme un succès.
`);
		process.exit(1);
	},
});

// ════════════════════════════════════════════════════════════════════════════
//  UN INTITULÉ DE SECTION NE S'ÉCRIT PAS EN DUR (22/09/2026)
// ════════════════════════════════════════════════════════════════════════════
//
//  🔴 `ChampSaisiPour` affichait « Saisi pour » alors que la table déclare
//  « Au nom de » depuis la recomposition du cadre (#1095). Deux noms pour une section,
//  dont un seul est déclaré : c'est celui qui n'est pas déclaré que l'écran
//  montrait, et personne ne pouvait le voir sans ouvrir le formulaire.
//
//  ⚠️ Ce qui est refusé : un `titre="…"` de `SectionFormulaire` dont le texte
//  est l'un des intitulés de la table. Les autres restent libres — une
//  section « Le contrat » ou « Activation » n'appartient pas au cadre, et le
//  contrôle n'a rien à en dire.
/**
 *  Les écrans qui portent des sections HORS du cadre, et leur raison.
 *
 *  ⚠️ Une exception qui cesse de servir fait échouer le contrôle : sans cela
 *  elle survivrait à son objet et couvrirait un défaut réintroduit au même
 *  endroit.
 */
const HORS_CADRE = {
	'components/FormulaireAnnonceHall.svelte':
		'une affiche de hall est un DOCUMENT imprimé, pas une entité du cadre : ' +
		'« Format » lui est propre et ne figure dans aucune déclaration (Titre, Périmètre ' +
		'et Pièces jointes y portent le nom commun depuis #1329).',
};

/** Les intitulés du cadre écrits en dur dans une source, ligne par ligne. PURE (#3452). */
function intitulesEnDur(relatif, texte, libellesCadre) {
	const trouves = [];
	//  Un intitulé traduit (`titre={$t('…')}`, #3300) se lit comme en clair.
	attributsEnClair(texte)
		.split('\n')
		.forEach((ligne, i) => {
			const m =
				balisesOuvrantes(ligne, 'SectionFormulaire')
					.map(({ balise }) => balise.match(/\btitre="([^"]+)"/))
					.find(Boolean) ?? ligne.match(/^\s*titre="([^"]+)"/);
			if (m && libellesCadre.has(m[1])) {
				trouves.push(`src/${relatif}:${i + 1}  titre="${m[1]}"`);
			}
		});
	return trouves;
}

/**
 * Les intitulés écrits en dur hors des écrans déclarés hors cadre, et les exceptions qui
 * ne servent plus — un écran hors cadre qui n'écrit plus aucun intitulé du cadre, ou qui
 * a disparu. `sources` : `[chemin depuis src/, texte]`. PURE — l'épreuve la rejoue (#3452).
 */
function relever(sources, libellesCadre, horsCadre) {
	const endur = [];
	const servies = new Set();
	for (const [relatif, texte] of sources) {
		const trouves = intitulesEnDur(relatif, texte, libellesCadre);
		const exception = Object.keys(horsCadre).find((f) => relatif.endsWith(f));
		if (exception) {
			if (trouves.length) servies.add(exception);
			continue;
		}
		endur.push(...trouves);
	}
	const mortes = Object.keys(horsCadre).filter((f) => !servies.has(f));
	return { endur, mortes };
}

if (process.argv.includes('--selftest')) {
	const { autotestIntitulesSection } = await import('./check-intitules-section.selftest.mjs');
	autotestIntitulesSection(relever);
}

const { endur: ENDUR, mortes } = relever(
	fichiersSources(RACINE, ['.svelte']).map((chemin) => [
		relative(RACINE, chemin).split(sep).join('/'),
		readFileSync(chemin, 'utf8'),
	]),
	new Set(Object.values(LIBELLES)),
	HORS_CADRE,
);
if (mortes.length > 0) {
	console.error(`\n✗ ${mortes.length} écran(s) déclaré(s) hors cadre qui ne le sont plus :\n`);
	for (const f of mortes) console.error(`  ${f} — ${HORS_CADRE[f]}`);
	console.error('\n  → retirer l’entrée de HORS_CADRE.\n');
	process.exit(1);
}
if (ENDUR.length > 0) {
	console.error(`\n✗ ${ENDUR.length} intitulé(s) de section du cadre écrit(s) en dur :\n`);
	for (const e of ENDUR) console.error(`  ${e}`);
	console.error(
		'\n  Le jour où la table renomme la section, ces écrans gardent l’ancien nom —' +
			'\n  et rien ne le dit, puisque le texte est juste au moment où on l’écrit.' +
			'\n\n  → titre={SECTIONS_LIBELLE.<id>}\n',
	);
	process.exit(1);
}

console.log(
	`✓ Intitulés de section : ${Object.keys(LIBELLES).length} déclarés, aucun réécrit dans un écran ` +
		`— ${Object.keys(HORS_CADRE).length} écran(s) hors cadre, déclaré(s).`,
);

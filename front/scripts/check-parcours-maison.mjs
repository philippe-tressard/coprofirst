#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **un contrôle lit ses fichiers par `fichiersSources`
 * (`lib-source-unique.mjs`), jamais par un parcours de dossiers recopié.**
 *
 * ## Le défaut (#3450, 13/12/2026)
 *
 * 98 des 172 contrôles appelaient `readdirSync` eux-mêmes : 103 fonctions,
 * 36 formes, dont quatre corps identiques aux noms près faisaient 60 copies.
 * Une portée recopiée diverge (`standards/05` §9) : la porte saute les
 * catalogues de traduction (#3300), et les copies ne le savaient pas.
 *
 * ## Ce qu'il vérifie
 *
 * Toute ligne de CODE d'un script de `front/scripts` qui parcourt un dossier
 * (`readdirSync`, `globSync`, `opendirSync`),
 * hors des bibliothèques `lib-*.mjs`. La porte doit l'appeler (témoin). Les
 * scripts qui le font encore sont nommés un par un dans `PARCOURS_A_MIGRER` :
 * la liste ne fait que baisser, et une entrée qui ne sert plus fait échouer
 * (le script a migré : la retirer dans le même lot).
 *
 * Lancer : node scripts/check-parcours-maison.mjs [--selftest]
 */
import {
	controler,
	fichiersSources,
	lignesPortant,
	plancherAtteint,
} from './lib-source-unique.mjs';

const RACINE = 'scripts';
const EXTENSIONS = ['.mjs', '.cjs', '.js'];
const PORTE = 'scripts/lib-source-unique.mjs';

/** Cas zéro : `front/scripts` portait plus de 240 scripts le 15/12/2026. */
const PLANCHER = 150;

const BIBLIOTHEQUE = /(^|\/)lib-[^/]+\.mjs$/;

/**
 * Un parcours de dossier, qualifié ou non (`fs.readdirSync(…)`) : `readdirSync`,
 * et ses deux équivalents, `globSync` et `opendirSync` — trois contrôles
 * parcouraient `src` par `globSync` sans que ce garde-fou les voie (revue, #3450).
 */
const appels = lignesPortant(/\b(?:readdirSync|globSync|opendirSync)\s*\(/);

/** Les lignes fautives d'un script. Les bibliothèques sont hors champ, sauf la porte (témoin). */
const fautes = (texte, rel) =>
	rel && BIBLIOTHEQUE.test(rel) && rel !== PORTE ? [] : appels(texte);

/** Les scripts qui parcourent encore leurs dossiers eux-mêmes (55 le 15/12/2026) — à migrer, ou à justifier. */
const A_MIGRER = 'parcourt ses dossiers lui-même : à passer sur `fichiersSources` (#3450)';
const PARCOURS_A_MIGRER = Object.fromEntries(
	[
		'catalogue-dynamiques/interface.mjs',
		'check-a11y.mjs',
		'check-accordeon.mjs',
		'check-api-svelte4.mjs',
		'check-cadre-geste.mjs',
		'check-catalogue.mjs',
		'check-catch-vide.mjs',
		'check-charte-valeurs.mjs',
		'check-client-api.mjs',
		'check-client-appele.mjs',
		'check-confirmation.mjs',
		'check-consignes.mjs',
		'check-couches.mjs',
		'check-css-orphelin.mjs',
		'check-droits-recomposes.mjs',
		'check-e2e-lectures.mjs',
		'check-e2e-test.mjs',
		'check-entete-page.mjs',
		'check-etage-libelle.mjs',
		'check-etats.mjs',
		'check-exports-morts.mjs',
		'check-formulaire-dans-section.mjs',
		'check-gardes-auth.mjs',
		'check-icones.mjs',
		'check-imports-declares.mjs',
		'check-imports-rattrapes.mjs',
		'check-libelles-soumission.mjs',
		'check-libelles-taches.mjs',
		'check-message-erreur.mjs',
		'check-modales.mjs',
		'check-nom-proprietaire.mjs',
		'check-noms.mjs',
		'check-notifications.mjs',
		'check-optimize-deps.mjs',
		'check-options-en-double.mjs',
		'check-options-publication.mjs',
		'check-pages.mjs',
		'check-perimetres.mjs',
		'check-pictogrammes.mjs',
		'check-plafond-liste.mjs',
		'check-poids-ouverture.mjs',
		'check-renouvellement-session.mjs',
		'check-routes-atteignables.mjs',
		'check-section-nommee.mjs',
		'check-seuil-listes-courtes.mjs',
		'check-sources-vides.mjs',
		'check-statuts.mjs',
		'check-sw-url.mjs',
		'check-tables-statuts.mjs',
		'check-teinte-perimetre.mjs',
		'check-texte.mjs',
		'check-types-locaux.mjs',
		'check-variables-css.mjs',
		'check-version-servie.mjs',
		'check-vocabulaire-ecran.mjs',
	].map((f) => [`scripts/${f}`, A_MIGRER]),
);

//  Le nom de la fonction est composé : écrit en clair, il ferait de ces cas
//  autant d'appels relevés dans ce fichier même.
const N = 'readdir' + 'Sync';
const G = 'glob' + 'Sync';
const O = 'opendir' + 'Sync';
const cas = [
	[`for (const e of ${N}(dir)) {`, 1],
	[`return fs.${N}(d, { withFileTypes: true });`, 1],
	[`const l = ${N} (racine);`, 1],
	//  Les autres façons de parcourir un dossier.
	[`for (const f of ${G}('**/*.svelte', { cwd: SRC })) {`, 1],
	[`const d = ${O}(racine);`, 1],
	//  Cité en commentaire, ou importé sans être appelé : rien.
	[`//  jamais ${N}(…) : fichiersSources`, 0],
	[`/* ${N}(dir) */`, 0],
	[`import { ${N} } from 'node:fs';`, 0],
	//  Par la porte : rien.
	["const tous = fichiersSources('src', ['.svelte']);", 0],
];

const selftest = process.argv.includes('--selftest');
const lus = fichiersSources(RACINE, EXTENSIONS).length;
if (!selftest && !plancherAtteint('Parcours de fichiers', lus, PLANCHER)) process.exit(1);

process.exit(
	controler({
		racine: RACINE,
		extensions: EXTENSIONS,
		temoin: PORTE,
		exceptions: PARCOURS_A_MIGRER,
		fautes,
		cas,
		ok: 'Parcours de fichiers : aucun nouveau hors de `fichiersSources`',
		ko: 'parcours de fichiers écrit(s) à la main dans front/scripts',
		conseil:
			'Un contrôle lit ses fichiers par `fichiersSources(racine, extensions)`\n' +
			'  (scripts/lib-source-unique.mjs) : une portée recopiée diverge (#3450).',
	}),
);

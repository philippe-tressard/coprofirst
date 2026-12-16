#!/usr/bin/env node
/**
 * Les seuils de format d'une affiche de hall sont écrits DEUX fois — et ils
 * doivent dire la même chose.
 *
 * ## Pourquoi deux copies
 *
 * L'API choisit le format ; l'écran en affiche une PRÉVISION pendant la saisie,
 * pour que le CS voie tout de suite quel feuillet sortira. Les deux contextes de
 * build sont `./api` et `./front` : rien de la racine n'entre dans les images, et
 * aucun fichier ne peut être partagé (mémoire `project_partage_front_api_impossible`).
 * Le seul motif viable est la copie, PLUS un contrôle qui compare.
 *
 * ## Pourquoi ce contrôle, maintenant (10/09/2026)
 *
 * Les seuils viennent d'être recalibrés sur une mesure du taux de remplissage —
 * signalé à l'écran : *« le mode auto n'est pas optimum, le but est que l'affiche
 * prenne moins de place sur le tableau d'affichage »*. Une annonce de 629
 * caractères sortait en A4 avec 45 % de blanc.
 *
 * Deux tables recopiées divergent au premier ajustement, et celle-ci vient d'en
 * subir un. Sans contrôle, l'écran annoncerait « A4 » pendant que l'API produit
 * un A5 — une prévision fausse est pire qu'aucune prévision.
 *
 * Usage : npm run lint:seuils-affiche   (`--selftest` : son épreuve, #3452)
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ICI = dirname(fileURLToPath(import.meta.url));
//  Les seuils sans photo vivent dans `annonce_hall.py`, ceux avec photo dans
//  `annonce_hall_photos.py` (24/10/2026) : on lit les deux, une table par nom.
const UTILS = join(ICI, '..', '..', 'api', 'app', 'utils');
const API = ['annonce_hall.py', 'annonce_hall_photos.py'].map((f) => join(UTILS, f));
const FRONT = join(ICI, '..', 'src', 'lib', 'components', 'FormulaireAnnonceHall.svelte');

function echouer(message) {
	console.error(`✗ ${message}`);
	process.exit(1);
}

/** Les couples (format, seuil) d'une table déclarée côté serveur ; `null` si absente. PURE. */
function seuilsApi(src, nom) {
	const bloc = src.match(new RegExp(String.raw`\n${nom}[^=]*=\s*\(([\s\S]*?)\n\)`));
	if (!bloc) return null;
	return [...bloc[1].matchAll(/\(\s*"(a\d)"\s*,\s*(\d+)\s*\)/g)].map((m) => [
		m[1].toUpperCase(),
		Number(m[2]),
	]);
}

/** Les couples (format, seuil) d'une table déclarée côté écran ; `null` si absente. PURE. */
function seuilsFront(src, nom) {
	const bloc = src.match(new RegExp(String.raw`const ${nom}[^=]*=\s*\[([\s\S]*?)\n\t\];`));
	if (!bloc) return null;
	return [...bloc[1].matchAll(/\[\s*'(A\d)'\s*,\s*(\d+)\s*\]/g)].map((m) => [m[1], Number(m[2])]);
}

//  Deux paires de tables (24/10/2026) : sans photo, et avec photo — la galerie
//  prend la place d'une partie du texte, et l'affiche ne descend pas sous l'A6.
const PAIRES = [
	['SEUILS_FORMAT', 'SEUILS'],
	['SEUILS_FORMAT_AVEC_PHOTOS', 'SEUILS_AVEC_PHOTOS'],
];

/**
 * Les écarts entre une table de l'API et son jumeau de l'écran, et le bilan de la
 * paire. Le dernier seuil de l'API est celui de l'A4 : il ne sert qu'à documenter le
 * point de débordement, l'écran n'a rien à en prévoir (au-delà, c'est A4 quoi qu'il
 * arrive). Il n'a donc pas de jumeau côté front, et c'est voulu. PURE (#3452).
 */
function comparer(api, front, nomApi, nomFront) {
	const ecarts = [];
	const attendus = api.filter(([fmt]) => fmt !== 'A4');
	if (attendus.length !== front.length) {
		ecarts.push(
			`${nomApi} déclare ${attendus.length} seuil(s) prévisibles (${attendus
				.map(([f]) => f)
				.join(', ')}), ${nomFront} ${front.length} (${front.map(([f]) => f).join(', ')})`,
		);
	}
	for (const [fmt, seuil] of attendus) {
		const jumeau = front.find(([f]) => f === fmt);
		if (!jumeau) ecarts.push(`${nomApi} ${fmt} : absent de ${nomFront}`);
		else if (jumeau[1] !== seuil)
			ecarts.push(`${nomApi} ${fmt} : API ${seuil}, écran ${jumeau[1]}`);
	}
	return { ecarts, bilan: `${nomFront} ${attendus.map(([f, s]) => `${f}≤${s}`).join(' · ')}` };
}

if (process.argv.includes('--selftest')) {
	const { autotestSeuilsAffiche } = await import('./check-seuils-affiche.selftest.mjs');
	autotestSeuilsAffiche({ seuilsApi, seuilsFront, comparer });
}

const srcApi = API.map((f) => readFileSync(f, 'utf8')).join('\n');
const srcFront = readFileSync(FRONT, 'utf8');
const ecarts = [];
const bilans = [];
for (const [nomApi, nomFront] of PAIRES) {
	const api = seuilsApi(srcApi, nomApi);
	if (!api) echouer(`Cas zéro : ${nomApi} introuvable côté API — contrôle inopérant.`);
	const front = seuilsFront(srcFront, nomFront);
	if (!front)
		echouer(`Cas zéro : la table ${nomFront} est introuvable côté front — contrôle inopérant.`);
	if (api.length === 0 || front.length === 0) {
		echouer(
			`Cas zéro : ${api.length} seuil(s) dans ${nomApi}, ${front.length} dans ${nomFront} — extraction cassée.`,
		);
	}
	const { ecarts: ecartsPaire, bilan } = comparer(api, front, nomApi, nomFront);
	ecarts.push(...ecartsPaire);
	bilans.push(bilan);
}

if (ecarts.length > 0) {
	console.error('✗ Les seuils de format d’affiche divergent entre l’API et l’écran :\n');
	for (const e of ecarts) console.error(`  • ${e}`);
	console.error(
		'\n  L’écran annoncerait un format que l’API ne produirait pas. Aligner\n' +
			'  `FormulaireAnnonceHall.svelte` sur `api/app/utils/annonce_hall*.py`.\n',
	);
	process.exit(1);
}

console.log(`✓ Seuils d’affiche identiques des deux côtés (${bilans.join(' ; ')}).`);

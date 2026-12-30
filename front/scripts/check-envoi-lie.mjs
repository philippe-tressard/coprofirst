#!/usr/bin/env node
/**
 * Garde-fou : un formulaire sait qu'une pièce jointe **part encore** (#4366).
 *
 * ## Le défaut
 *
 * `FichiersUpload` envoie un fichier dès qu'il est choisi, et l'objet part ensuite avec son
 * adresse. Quatre formulaires ne savaient rien de l'envoi en cours : « Enregistrer » restait
 * actif, et l'objet partait SANS la photo, sans un mot.
 *
 * ## Ce qui est vérifié
 *
 * `FichiersUpload` expose `envoi` ; un composant qui le reçoit par `bind:envoi` et l'expose à
 * son tour (`export let envoi`) est un RELAIS, jugé comme lui. À chaque appel :
 *
 *   1. `envoi` est LIÉ (`bind:envoi`) — sauf en lecture seule, en envoi différé (le fichier
 *      part après la création), ou quand l'appel n'ouvre aucune pièce jointe ;
 *   2. la variable liée SERT : elle est relayée, ou lue ailleurs que dans sa déclaration.
 *
 * Les dépôts qui s'attachent d'eux-mêmes à un objet EXISTANT ne perdent rien : `SANS_PERTE`
 * les nomme, avec leur raison, et le contrôle échoue si l'un ne sert plus.
 */
import { readFileSync } from 'node:fs';
import { basename, relative, sep } from 'node:path';

import { autotest } from './lib-autotest.mjs';
import { balisesOuvrantes, ligneDe } from './lib-balises.mjs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { fichiersSources } from './lib-source-unique.mjs';

const RACINE = new URL('../src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const ORIGINE = 'FichiersUpload';

const SANS_PERTE = {
	'lib/components/AnnonceCard.svelte':
		"« Gérer les photos » d'une annonce publiée : chaque photo s'attache à elle dès son envoi",
	'lib/components/DocumentsRattaches.svelte':
		"les fichiers attendent la création (différé), puis s'attachent un à un à l'objet existant",
	'lib/components/plan-lots/PhotosSousSol.svelte':
		"aucun « Enregistrer » : chaque photo s'attache au niveau ou à la place dès son envoi",
};

/** L'attribut `nom` de la balise : `null` absent, `true` nu, sinon son expression. PURE. */
function attribut(balise, nom) {
	const m = new RegExp(`[\\s]${nom}(?:=\\{([^}]*)\\})?(?=[\\s/>])`).exec(balise);
	return m ? (m[1] ?? true) : null;
}

/** La variable qu'un appel lie à `envoi` ; `null` si rien n'est lié. PURE. */
function variableLiee(balise) {
	const v = attribut(balise, 'bind:envoi');
	return v === true ? 'envoi' : v;
}

/** L'appel peut-il perdre un fichier ? `avecPieces` : le relais n'en ouvre que sur demande. PURE. */
function peutPerdre(balise, avecPieces) {
	if (attribut(balise, 'readonly') === true) return false;
	if (attribut(balise, 'differe') === true || attribut(balise, 'differes') === true) return false;
	return !avecPieces || /[\s{]avec(Photos|Documents)\b/.test(balise);
}

/**
 * Les relais, de proche en proche. PURE : `sources` associe un nom de composant à son texte.
 * Rend une `Map` : nom → vrai s'il n'ouvre des pièces jointes que sur demande.
 */
export function relais(sources) {
	const trouves = new Map([[ORIGINE, false]]);
	for (let avant = 0; avant !== trouves.size;) {
		avant = trouves.size;
		for (const [nom, source] of Object.entries(sources)) {
			if (trouves.has(nom) || !/export\s+let\s+envoi\b/.test(source)) continue;
			const recoit = [...trouves.keys()].some((r) =>
				balisesOuvrantes(source, r).some((b) => variableLiee(b.balise) === 'envoi'),
			);
			if (recoit) trouves.set(nom, /export\s+let\s+avec(Photos|Documents)\b/.test(source));
		}
	}
	return trouves;
}

/** Les appels fautifs d'une source : `non lié`, ou `sans effet`. PURE. */
export function fautes(source, porteurs) {
	const trouvees = [];
	for (const [porteur, avecPieces] of porteurs) {
		for (const { balise, index } of balisesOuvrantes(source, porteur)) {
			if (!peutPerdre(balise, avecPieces)) continue;
			const variable = variableLiee(balise);
			let quoi = null;
			if (variable === null) quoi = 'non lié';
			else if (!new RegExp(`export\\s+let\\s+${variable}\\b`).test(source)) {
				const lectures = source
					.replace(/bind:envoi(=\{[^}]*\})?/g, '')
					.replace(new RegExp(`\\blet\\s+${variable}\\b[^;]*;`), '');
				if (!new RegExp(`(?<![\\w.-])${variable}(?![\\w-])`).test(lectures)) quoi = 'sans effet';
			}
			if (quoi) trouvees.push({ ligne: ligneDe(source, index), porteur, quoi });
		}
	}
	return trouvees;
}

if (process.argv.includes('--selftest')) {
	const porteurs = new Map([
		[ORIGINE, false],
		['ChampsCommuns', true],
	]);
	const { cas, verifier, fin } = autotest('lint:envoi-lie', (source) =>
		fautes(source, porteurs).map((f) => f.quoi),
	);
	cas('le cas réel : rien de lié', ['non lié'], '<FichiersUpload bind:urls={photos} />');
	cas(
		'lié, et lu par le bouton',
		[],
		'let envoi = false;<FichiersUpload bind:envoi /><button disabled={!valide || envoi}>',
	);
	cas(
		'lié sous un autre nom',
		[],
		'let part = false;<FichiersUpload bind:envoi={part} /><Pied desactive={part} />',
	);
	cas(
		'lié sans que rien le lise',
		['sans effet'],
		'let envoi = false;<FichiersUpload bind:envoi />',
	);
	cas('relayé par une prop', [], 'export let envoi = false;<FichiersUpload bind:envoi />');
	cas('lecture seule', [], '<FichiersUpload urls={u} readonly size={64} />');
	cas('envoi différé', [], '<FichiersUpload differe bind:fichiers={f} />');
	cas('différé selon le cas : jugé', ['non lié'], '<FichiersUpload differe={d} bind:urls={u} />');
	cas('un relais qui ouvre des pièces', ['non lié'], '<ChampsCommuns avecPhotos={x > 0} />');
	cas('le relais coupé, forme courte', ['non lié'], '<ChampsCommuns {avecPhotos} bind:photos />');
	cas('un relais sans pièce jointe', [], '<ChampsCommuns avecPerimetre />');
	cas('un relais en différé', [], '<ChampsCommuns avecPhotos={x} differes />');
	verifier(
		'les relais, de proche en proche',
		[ORIGINE, 'Section', 'Champs'],
		[
			...relais({
				Champs: 'export let avecPhotos = false;export let envoi = false;<Section bind:envoi />',
				Section: 'export let envoi = false;<FichiersUpload bind:envoi />',
				//  Son `envoi` à lui n'a rien à voir avec un fichier.
				Apercu: 'export let envoi = false;<button disabled={envoi}>',
			}).keys(),
		],
	);
	fin();
}

const fichiers = fichiersSources(RACINE, ['.svelte']).map((chemin) => ({
	relatif: relative(RACINE, chemin).split(sep).join('/'),
	nom: basename(chemin, '.svelte'),
	source: neutraliserCommentaires(readFileSync(chemin, 'utf8')),
}));
const porteurs = relais(Object.fromEntries(fichiers.map((f) => [f.nom, f.source])));
const refus = [];
const servies = new Set();
let appels = 0;
for (const { relatif, source } of fichiers) {
	for (const p of porteurs.keys()) appels += balisesOuvrantes(source, p).length;
	for (const f of fautes(source, porteurs)) {
		if (SANS_PERTE[relatif]) servies.add(relatif);
		else
			refus.push(
				`src/${relatif}:${f.ligne}  <${f.porteur}> : ` +
					(f.quoi === 'non lié'
						? "`envoi` n'est pas lié — enregistrer pendant l'envoi perdrait la pièce"
						: '`envoi` est lié, et rien ne le lit — il doit désactiver « Enregistrer »'),
			);
	}
}
for (const f of Object.keys(SANS_PERTE))
	if (!servies.has(f)) refus.push(`src/${f}  exception SANS_PERTE qui ne sert plus — la retirer`);

//  Cas zéro : sans relais ni appel, le motif a dérivé et le contrôle ne mesure rien.
if (porteurs.size < 2 || appels === 0) {
	console.error(
		'\n✗ Cas zéro : aucun relais ou aucun appel trouvé — le contrôle ne mesure rien.\n',
	);
	process.exit(1);
}
if (refus.length > 0) {
	console.error(`\n✗ ${refus.length} dépôt(s) de fichier dont l'envoi en cours est ignoré :\n`);
	for (const r of refus) console.error(`  ${r}`);
	console.error(
		'\n  → `let envoi = false;`, `bind:envoi` sur le composant, puis `envoi` dans ce qui' +
			"\n    désactive l'enregistrement (`desactive={… || envoi}`).\n",
	);
	process.exit(1);
}
console.log(
	`✓ Envoi en cours : ${appels} appel(s) de ${porteurs.size} composant(s) de dépôt, aucun ne perd une pièce.`,
);

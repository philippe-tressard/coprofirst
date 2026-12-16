#!/usr/bin/env node
/**
 * Garde-fou : le mot de CODE ne sort pas dans un libellé que l'on LIT.
 *
 * ## 🔴 Le défaut (#1107, 21/09/2026)
 *
 * Après le renommage **Tickets → Affaires** (v2.1.0), les libellés d'action sont
 * restés à l'ancien vocabulaire — ou n'ont jamais suivi celui du menu :
 *
 *     + Nouvelle Publication      alors que la page s'appelle « Actualités »
 *     Signaler un problème        alors que l'objet s'appelle « Affaire »
 *     Ticket supprimé             dans un toast
 *
 * « Publication » est le nom du **modèle**, pas celui que l'utilisateur lit —
 * exactement la distinction déjà tranchée pour `TicketEvolution` / « Suite ». Le
 * renommage v2.1.0 a traité les écrans, la FAQ, le README et le manuel ; il n'a
 * pas traité les **verbes d'action**. Le mot de code a fui jusqu'au bouton.
 *
 * Le ticket en citait trois. Un relevé mécanique en a trouvé **vingt**, dans
 * seize fichiers — c'est la leçon de `project_doublons_trouves_mecaniquement` :
 * ce qu'on ne peut pas voir en relisant, un script le compte.
 *
 * ## 🔴 La liste des mots interdits n'est PAS écrite ici
 *
 * Elle se lit dans `src/lib/entites/*.ts`, où chaque entité renommée déclare son
 * `motDeCode` à côté de son `libelle`. Un troisième renommage n'ajoutera qu'une
 * ligne à sa déclaration, et ce contrôle le suivra sans qu'on y pense. Une liste
 * recopiée ici aurait divergé au premier.
 *
 * C'est aussi pourquoi ce contrôle vit côté front et non dans
 * `api/tests/test_vocabulaire_affaire.py`, qui lit les **sources de texte
 * servi** (pages.ts, FAQ, courriels, README, manuel) et **déclare ne pas lire
 * les `.svelte`** : *« le mot y apparaît des deux façons, en libellé et en
 * identifiant, sur la même ligne »*. Il a raison — et c'est justement ce que les
 * PORTES ci-dessous résolvent : on ne cherche pas le mot n'importe où, on le
 * cherche **là où un texte est composé pour être affiché**.
 *
 * ## Ce qui est vérifié
 *
 * 1. aucun `motDeCode` dans un libellé visible, hors exceptions déclarées ;
 * 2. `libelleNouveau` et `libelleModifier` **contiennent** le `libelle` — mais
 *    pour les seules entités qui portent un `motDeCode`. Ailleurs, un nom
 *    d'usage plus court est légitime (« Déposer une annonce » pour « Petite
 *    annonce »), et l'exiger ferait crier le contrôle sur du juste ;
 * 3. aucun `libelle` d'entité ne porte son propre `motDeCode` (le défaut
 *    d'origine : la source du bon mot affirmait le mauvais).
 *
 * Usage : npm run lint:vocabulaire-ecran  ·  --selftest pour exercer le contrôle
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

import {
	incoherencesDeclaration,
	libellesFautifs,
	texteVisibleFautif,
	vocabulaireDeclare,
} from './lib-vocabulaire.mjs';
import {
	bilanAnglais,
	EXCEPTIONS_ANGLAIS,
	MOTS_ANGLAIS,
	motsAnglaisFautifs,
} from './lib-mots-anglais.mjs';

const RACINE = join(dirname(fileURLToPath(import.meta.url)), '..');
const SOURCE = join(RACINE, 'src');
const ENTITES = join(SOURCE, 'lib', 'entites');
const FICHIER_GESTES = join(SOURCE, 'lib', 'gestes.ts');
const TYPES_SECTIONS = join(ENTITES, 'types.ts');

/**
 * Où le mot est bien le bon — chacune avec sa raison.
 *
 * 🔴 Une seule à ce jour, et elle tient à un homonyme : « publication » y
 * désigne **l'acte de publier** (épingler, rendre confidentiel, mettre en
 * brouillon), pas l'objet. Le remplacer par « actualité » rendrait la phrase
 * fausse — ces options gouvernent aussi des affaires et des événements.
 *
 * ⚠️ Une exception qui cesse de servir fait ÉCHOUER le contrôle : sans cela elle
 * survivrait à son objet et couvrirait un défaut réintroduit au même endroit.
 */
const EXCEPTIONS = [
	{
		texte: 'Options de publication',
		raison:
			"« publication » y est l'ACTE de publier, pas l'objet — la section sert aussi aux affaires et aux événements",
	},
	{
		texte: 'modifiable après publication',
		raison:
			'même homonyme, relevé par la porte du TEXTE AFFICHÉ (#1123) : « après publication » ' +
			"désigne le moment où l'on a publié, pas l'objet publié — le remplacer par " +
			'« après actualité » ne voudrait rien dire',
	},
	{
		texte: 'publication en double',
		raison:
			'le signalement vise tout contenu (annonce, idée, affaire, commentaire) : « publication » ' +
			"y est ce qui a été publié deux fois, pas le modèle — texte d'avant #3300, devenu " +
			'visible au contrôle quand il est passé par `t(…)`',
	},
	{
		texte: 'la publication',
		raison:
			'`BoutonLien` sert à toutes les cartes (annonce, sondage, affaire…) : son nom par défaut, ' +
			"annoncé à la voix, désigne l'élément quel qu'il soit — texte d'avant #3300, devenu " +
			'visible au contrôle quand il est passé par `$t(…)`',
	},
	{
		texte: 'affaire@example.com',
		raison:
			"l'exemple d'adresse de réception : la boîte réelle s'appelle `affaire@` et ne change " +
			"pas avec le mot de l'écran (#3643) — c'est un nom de boîte, pas un libellé",
	},
];

function fichiers(dir) {
	const sortie = [];
	for (const nom of readdirSync(dir)) {
		const chemin = join(dir, nom);
		if (statSync(chemin).isDirectory()) sortie.push(...fichiers(chemin));
		else if (/\.(svelte|ts)$/.test(nom)) sortie.push(chemin);
	}
	return sortie;
}

if (process.argv.includes('--selftest')) {
	const { selftestVocabulaire } = await import('./check-vocabulaire-ecran.selftest.mjs');
	selftestVocabulaire(EXCEPTIONS);
}

const sources = readdirSync(ENTITES)
	.filter((n) => n.endsWith('.ts') && n !== 'types.ts')
	.map((n) => ({ fichier: `lib/entites/${n}`, source: readFileSync(join(ENTITES, n), 'utf8') }));

const entites = vocabulaireDeclare(sources);

//  🔴 Les libellés de SECTION abandonnés — troisième source, même règle.
//
//  `SectionWorkflow` a affiché « Workflow » deux lots après que le cadre l'eut
//  renommé « Suivi » : son intitulé était écrit en dur, et `lint:etats` ne le
//  voyait pas — il ne lit que les fichiers qui consomment une entité, et ce
//  composant-là n'en consomme aucune. Ici, il n'y a rien à consommer : le mot
//  suffit.
const srcSections = readFileSync(TYPES_SECTIONS, 'utf8');
const blocAbandon = srcSections.slice(
	srcSections.indexOf('SECTIONS_LIBELLE_ABANDONNE'),
	srcSections.indexOf('};', srcSections.indexOf('SECTIONS_LIBELLE_ABANDONNE')),
);
const libellesAbandonnes = [...blocAbandon.matchAll(/^\s+'?([A-ZÀ-Ü][^':]*?)'?:\s*'/gm)].map((m) =>
	m[1].trim(),
);

//  Les gestes renommés, lus dans `lib/gestes.ts` — même règle, autre source.
const motsAbandonnes = [
	...readFileSync(FICHIER_GESTES, 'utf8').matchAll(/motAbandonne:\s*'([^']+)'/g),
].map((m) => m[1]);

//  🔴 Cas zéro : un relevé vide ne se distingue pas d'une lecture ratée. Le
//  témoin est le nombre d'entités lues — s'il tombe à zéro, c'est la forme de la
//  déclaration qui a bougé, pas le dépôt qui s'est assaini.
if (!entites.length) {
	console.error(
		'\n✗ Cas zéro : aucune entité lue dans `lib/entites/`. Soit la forme de la\n' +
			'  déclaration a changé, soit le répertoire a bougé — ne pas lire ceci comme\n' +
			'  un succès.\n',
	);
	process.exit(1);
}

const incoherences = incoherencesDeclaration(entites);
if (incoherences.length) {
	console.error('\n✗ La déclaration du vocabulaire se contredit :\n');
	for (const f of incoherences) console.error(`   ${f}`);
	console.error(
		'\n  🔴 C’est le défaut d’origine de #1107 : `libelle` disait « à l’écran »' +
			'\n  et portait le mot du modèle. La source du bon mot affirmait le mauvais.\n',
	);
	process.exit(1);
}

const motsDeCode = [
	...entites.map((e) => e.motDeCode).filter(Boolean),
	//  L'ancien mot d'ÉCRAN d'une entité renommée (« affaire », #3643) : même refus.
	...entites.map((e) => e.libelleAbandonne).filter(Boolean),
	...motsAbandonnes,
	...libellesAbandonnes,
];
const fautifs = [];
const exceptionsVues = new Set();
let libellesVus = 0;
const anglais = [];
const exceptionsAnglaisVues = new Set();
let fichiersLus = 0;

for (const chemin of fichiers(SOURCE)) {
	const rel = relative(SOURCE, chemin).split(sep).join('/');
	if (rel.startsWith('lib/entites/')) continue;

	const source = readFileSync(chemin, 'utf8');
	for (const e of EXCEPTIONS) if (source.includes(e.texte)) exceptionsVues.add(e.texte);

	//  DEUX portes, et il a fallu #1123 pour que la seconde existe : les
	//  attributs (`PORTES`) et le TEXTE du balisage. Un mot de modèle dans un
	//  `<p>` ne passait par aucun contrôle.
	const fautes = [
		...libellesFautifs(source, motsDeCode, EXCEPTIONS),
		...(chemin.endsWith('.svelte') ? texteVisibleFautif(source, motsDeCode, EXCEPTIONS) : []),
	];
	libellesVus += fautes.length;
	if (fautes.length) fautifs.push({ rel, fautes });

	//  🔴 Le français exclusif (#1579) : mêmes portes, autre liste — des mots
	//  d'interface anglais, déclarés dans `lib-mots-anglais.mjs`.
	fichiersLus += 1;
	for (const e of EXCEPTIONS_ANGLAIS)
		if (source.includes(e.texte)) exceptionsAnglaisVues.add(e.texte);
	const fautesAnglais = motsAnglaisFautifs(source, chemin.endsWith('.svelte'));
	if (fautesAnglais.length) anglais.push({ rel, fautes: fautesAnglais });
}

const exceptionsMortes = EXCEPTIONS.filter((e) => !exceptionsVues.has(e.texte));
if (bilanAnglais(anglais, exceptionsAnglaisVues, fichiersLus)) process.exit(1);

if (fautifs.length) {
	console.error(
		`\n✗ Le mot du MODÈLE, ou un mot que l’écran a abandonné, sort dans ${libellesVus} libellé(s) que l’on lit :\n`,
	);
	for (const f of fautifs) {
		for (const o of f.fautes) console.error(`   ${f.rel}:${o.ligne}  (${o.porte})  « ${o.texte} »`);
	}
	console.error(
		'\n  🔴 « Publication » et « Ticket » sont des noms de MODÈLE. L’écran dit' +
			'\n  « Actualité » et « Dossier » — décisions v2.0.0, puis #3643 (« Affaire »' +
			'\n  jusqu’au 16/12/2026, `libelleAbandonne`). Le renommage v2.1.0 a traité les' +
			'\n  écrans mais pas les VERBES D’ACTION : le mot de code a fui jusqu’au bouton.' +
			'\n\n  Le bon mot se lit dans `lib/entites/<entité>.ts` — `libelle`,' +
			'\n  `libelleNouveau`, `libelleModifier` — et ne se réécrit pas dans un écran.\n',
	);
	process.exit(1);
}

if (exceptionsMortes.length) {
	console.error('\n✗ Exception(s) déclarée(s) qui ne servent plus :\n');
	for (const e of exceptionsMortes) console.error(`   « ${e.texte} » — ${e.raison}`);
	console.error(
		'\n  Une exception qui survit à son objet couvre un défaut réintroduit au' +
			'\n  même endroit. La retirer d’`EXCEPTIONS`.\n',
	);
	process.exit(1);
}

console.log(
	`✓ Vocabulaire d’écran : ${entites.length} entité(s) déclarée(s), ` +
		`${motsDeCode.length} mot(s) de modèle surveillé(s) (${motsDeCode.join(', ')}), ` +
		`aucun dans un libellé — ${EXCEPTIONS.length} exception(s), toutes encore utiles ; ` +
		`${MOTS_ANGLAIS.length} mot(s) anglais refusé(s), aucun relevé.`,
);

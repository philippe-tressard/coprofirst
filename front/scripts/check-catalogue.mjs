#!/usr/bin/env node
/**
 * Garde-fou : **toute clé de traduction a sa traduction anglaise**, et le catalogue ne
 * porte rien d'autre (#3299, chantier bilingue #3291).
 *
 * ## Pourquoi
 *
 * L'interface a l'anglais pour seconde langue, en catalogue aux clés FRANÇAISES
 * (`standards/11` §8) : `t('Se connecter')` rend « Sign in » quand la langue est
 * l'anglais, et la clé elle-même sinon. Une clé oubliée au catalogue ne casse rien à
 * l'écran — elle s'affiche en français au milieu de l'anglais, sans un mot. Ce contrôle
 * est le seul à le voir. Il refuse, avec les règles de `lib-catalogue.mjs` :
 *
 *  1. une clé employée sans traduction, et une traduction employée nulle part ;
 *  2. une clé non littérale (`t(variable)`) hors des appels DÉCLARÉS ci-dessous, dont
 *     les clés possibles se lisent dans leur source ;
 *  3. une variable `{nom}` perdue ou ajoutée par la traduction ;
 *  4. un terme de copropriété traduit autrement que par le glossaire unique du serveur
 *     (`api/app/contrat/glossaire.json`, servi par `GET /glossaire`, #3296) — lu ici
 *     comme un fichier du dépôt, jamais copié dans le front ;
 *  5. une clé traduite dans deux domaines, ou un domaine absent du catalogue publié ;
 *  6. du texte écrit en dur dans une ZONE TRADUITE — toute route hors `EN_ATTENTE`, et ce
 *     qu'elle importe —, balisage, attribut lu ou toast ;
 *  7. le rendu serveur asynchrone, qui mêlerait la langue de deux requêtes
 *     (`renduAsynchrone`) ;
 *  8. une clé à contexte (`Titre|rubrique`, `#lib/i18n/contexte`) non déclarée dans
 *     `catalogue-contextes.mjs`, employée hors de ses fichiers, ou une clé nue là où elle
 *     sert (`lib-contextes.mjs`, #3382).
 *  9. un libellé par défaut de prop écrit en français dans un composant d'une zone traduite
 *     (`export let libelle = 'Enregistrer'`, `libellesParDefaut`, #3415) : il se rend tel
 *     quel ; la forme admise est `= undefined`, rendue `{libelle ?? $t('…')}`.
 * 10. un nom invariable du français traduit par un « (s) » (« {n} mois » → « {n} month(s) ») :
 *     il s'accorde par `$tn('{n} mois|singulier', '{n} mois', n)` (`pluriels`, #3333).
 * 11. un fragment de phrase — espace en tête ou en fin, apostrophe finale (`estFragment`,
 *     #3333) : une clé par phrase, le mot en valeur par `PhraseBalisee`.
 * 12. une phrase coupée autour d'une balise, `{$t('…')} <strong>` ou `</strong> {$t('…')}`
 *     (`lib-phrases-coupees.mjs`, #3422), sous un plafond par fichier qui ne fait que baisser
 *     (`catalogue-phrases-coupees.mjs`).
 *
 * Les mots anglais d'interface restent refusés hors du catalogue (`lint:vocabulaire-ecran`) :
 * ses portes lisent un libellé — balisage, `toast(…)`, clé `t('…')` —, jamais la valeur
 * d'une entrée du catalogue.
 *
 * Lancer : node scripts/check-catalogue.mjs [--selftest]
 */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join, posix, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import {
	appelsDeTraduction,
	libellesParDefaut,
	codesDeRefusInconnus,
	estCatalogueTraduit,
	fautesDuCatalogue,
	fichiersAtteints,
	modulesImportes,
	renduAsynchrone,
	texteEnDur,
	toastsEnDur,
} from './lib-catalogue.mjs';
import { casCatalogue } from './lib-catalogue-cas.mjs';
import {
	casPhrasesCoupees,
	fautesDesPhrasesCoupees,
	jonctionsCoupees,
} from './lib-phrases-coupees.mjs';
import { NON_PHRASES, PLAFONDS_PHRASES_COUPEES } from './catalogue-phrases-coupees.mjs';
import { HOMONYMES_ADMIS } from './catalogue-homonymes-admis.mjs';
import { GLOSSAIRE_HORS_NOTION, RETIREES_HORS_NOTION } from './catalogue-hors-notion.mjs';
import { fautesHomonymes, pairesDeLApi } from './lib-homonymes.mjs';
import { CLES_A_CONTEXTE } from './catalogue-contextes.mjs';
import { fautesDesContextes, pluriels } from './lib-contextes.mjs';
import { lecteur } from './tables-clients.lecture.mjs';

const FRONT = fileURLToPath(new URL('../', import.meta.url));
const SOURCE = join(FRONT, 'src');
const CATALOGUE = 'src/lib/i18n/en';
const PUBLIE = `${CATALOGUE}/index.ts#CATALOGUE_EN`;
const GLOSSAIRE = join(FRONT, '..', 'api', 'app', 'contrat', 'glossaire.json');
const lire = (chemin) => readFileSync(join(FRONT, chemin), 'utf8');
const valeur = lecteur(lire);

/**
 * Les ZONES TRADUITES se déclarent par leurs ROUTES : tout `routes/` l'est, sauf les
 * dossiers EN ATTENTE ci-dessous, et chaque composant ou module qu'une route traduite
 * importe, de proche en proche, l'est aussi (`fichiersAtteints`, #3300) — un composant
 * neuf posé dans un écran traduit l'est d'office, sans liste à tenir. Tout ce qui s'y
 * lit passe par `$t(…)` ; un texte qui reste en français le dit par `lang="fr"`.
 *
 * Une entrée en attente dit qui la lèvera ; une entrée dont le dossier n'existe plus
 * fait échouer.
 */
const EN_ATTENTE = {
	'routes/mentions-legales/': 'le cadre juridique reste en français (#3299) jusqu’à #3303',
	'routes/politique-de-confidentialite/':
		'le cadre juridique reste en français (#3299) jusqu’à #3303',
};

/** Une traduction égale à sa clé, voulue : la raison dit pourquoi. Les domaines du
 *  lot 5 et suivants déclarent les leurs dans `catalogue-dynamiques/<domaine>.mjs`
 *  (`export const IDENTIQUES`). */
const IDENTIQUES = {
	FAQ: 'sigle employé tel quel en anglais',
	Notifications: 'même mot dans les deux langues',
	Menu: 'même mot dans les deux langues',
	Email: 'même mot dans les deux langues',
	Guide: 'même mot dans les deux langues — le manuel anglais existe depuis #3339',
};

/**
 * Les appels à clé NON littérale admis, et la source de leurs clés possibles — lue,
 * jamais recopiée. Une déclaration qui ne sert plus fait échouer. Une par domaine, dans
 * `catalogue-dynamiques/<domaine>.mjs` (#3300) : chaque module exporte
 * `declarations({ lire, valeur, SOURCE })` → `[{ fichier, raison, cles: () => [clé] }]`.
 */
const DOSSIER_DYNAMIQUES = fileURLToPath(new URL('./catalogue-dynamiques/', import.meta.url));
const DYNAMIQUES = [];
for (const nom of readdirSync(DOSSIER_DYNAMIQUES)
	.filter((n) => n.endsWith('.mjs'))
	.sort()) {
	const module = await import(pathToFileURL(join(DOSSIER_DYNAMIQUES, nom)).href);
	DYNAMIQUES.push(...(module.declarations?.({ lire, valeur, SOURCE }) ?? []));
	for (const [cle, raison] of Object.entries(module.IDENTIQUES ?? {})) {
		if (cle in IDENTIQUES) throw new Error(`IDENTIQUES : « ${cle} » déclarée deux fois (${nom})`);
		IDENTIQUES[cle] = raison;
	}
}

const cas = [];
function verifier(titre, obtenu, attendu) {
	const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
	cas.push({ titre, ok, obtenu, attendu });
	console.log(`  ${ok ? '✓' : '✗'} ${titre}`);
}

if (process.argv.includes('--selftest')) {
	casCatalogue(verifier);
	casPhrasesCoupees(verifier);
	const echecs = cas.filter((c) => !c.ok);
	for (const c of echecs)
		console.error(
			`\n✗ ${c.titre}\n  attendu : ${JSON.stringify(c.attendu)}\n  obtenu  : ${JSON.stringify(c.obtenu)}`,
		);
	if (!echecs.length) console.log(`\n✓ selftest : ${cas.length} cas, tous vérifiés.`);
	//  Quitter après l'écriture : `process.exit` seul couperait une sortie envoyée dans un tube.
	await new Promise((fin) => process.stdout.write('', () => process.stderr.write('', fin)));
	process.exit(echecs.length ? 1 : 0);
}

function fichiers(dir) {
	const sortie = [];
	for (const nom of readdirSync(dir)) {
		const chemin = join(dir, nom);
		if (statSync(chemin).isDirectory()) sortie.push(...fichiers(chemin));
		else if (/\.(svelte|ts)$/.test(nom)) sortie.push(chemin);
	}
	return sortie;
}

const fautes = [];

//  Le catalogue : un fichier par domaine, une constante exportée chacun, réunis dans
//  `index.ts` — la table que `tables-clients.json` publie aux apps.
const domaines = {};
for (const nom of readdirSync(join(FRONT, CATALOGUE)).filter((n) => n.endsWith('.ts'))) {
	if (nom === 'index.ts') continue;
	const texte = lire(`${CATALOGUE}/${nom}`);
	const exports = [...texte.matchAll(/export const ([A-Z][A-Z0-9_]*)\b/g)].map((m) => m[1]);
	if (exports.length !== 1) {
		fautes.push(
			`${CATALOGUE}/${nom} : un domaine exporte UNE constante (${exports.length} lue(s))`,
		);
		continue;
	}
	domaines[nom.replace(/\.ts$/, '')] = valeur(`${CATALOGUE}/${nom}`, exports[0], true);
}
const [cheminPublie, nomPublie] = PUBLIE.split('#');
const fusion = valeur(cheminPublie, nomPublie, true);

const utilisees = [];
const dynamiques = [];
let lus = 0;
const coupees = {};
for (const chemin of fichiers(SOURCE)) {
	const rel = relative(SOURCE, chemin).split(sep).join('/');
	if (estCatalogueTraduit(rel)) continue;
	lus += 1;
	const source = readFileSync(chemin, 'utf8');
	const n = rel.endsWith('.svelte') ? jonctionsCoupees(source) : 0;
	if (n) coupees[rel] = n;
	const { cles, dynamiques: d } = appelsDeTraduction(source);
	utilisees.push(...cles.map((c) => ({ fichier: rel, ...c })));
	dynamiques.push(...d.map((x) => ({ fichier: rel, ...x })));
}

fautes.push(...fautesDesPhrasesCoupees(coupees, PLAFONDS_PHRASES_COUPEES, NON_PHRASES));

const glossaire = JSON.parse(readFileSync(GLOSSAIRE, 'utf8')).termes;
const declarees = DYNAMIQUES.map((d) => ({ ...d, cles: d.cles() }));
fautes.push(
	...fautesDuCatalogue({
		utilisees,
		dynamiques,
		declarees,
		domaines,
		fusion,
		glossaire,
		identiques: IDENTIQUES,
		horsNotion: GLOSSAIRE_HORS_NOTION,
		retireesHorsNotion: RETIREES_HORS_NOTION,
	}),
);

//  Les clés à contexte (#3382) : littérales, et celles des appels dynamiques déclarés — le
//  libellé d'une section du cadre (`SECTIONS_LIBELLE`) ne prend jamais celle d'une rubrique.
fautes.push(
	...fautesDesContextes({
		emplois: [
			...utilisees.map((u) => ({ ...u, ou: `${u.fichier}:${u.ligne}` })),
			...declarees.flatMap((d) =>
				d.cles.map((cle) => ({ fichier: d.fichier, cle, ou: `${d.fichier} (dynamique)` })),
			),
		],
		declarees: CLES_A_CONTEXTE,
		reunion: fusion,
	}),
);
//  Un nom invariable en français s'accorde en anglais par `$tn('…|singulier', '…', n)`,
//  jamais par un « (s) » de la traduction (#3333).
fautes.push(...pluriels(fusion));

//  Les zones traduites : les routes hors attente, et ce qu'elles importent.
for (const dossier of Object.keys(EN_ATTENTE))
	if (!existsSync(join(SOURCE, dossier)))
		fautes.push(`EN_ATTENTE : « ${dossier} » n'existe plus — retirer l'entrée`);
const parChemin = new Map(
	fichiers(SOURCE).map((f) => [relative(SOURCE, f).split(sep).join('/'), f]),
);
function resoudre(depuis, module) {
	let base;
	if (module.startsWith('#lib/')) base = `lib/${module.slice(5)}`;
	else if (module.startsWith('.')) base = posix.join(posix.dirname(depuis), module);
	else return null;
	return [base, `${base}.ts`, `${base}.svelte`, `${base}/index.ts`].find((c) => parChemin.has(c));
}
const dependances = (rel) =>
	estCatalogueTraduit(rel)
		? []
		: modulesImportes(readFileSync(parChemin.get(rel), 'utf8'))
				.map((m) => resoudre(rel, m))
				.filter(Boolean);
const racines = [...parChemin.keys()].filter(
	(rel) => rel.startsWith('routes/') && !Object.keys(EN_ATTENTE).some((d) => rel.startsWith(d)),
);
let zonesLues = 0;
//  Les noms de section, que `titreSection` traduit au rendu : un défaut de prop qui en est un
//  passe (`libellesParDefaut`). Lus dans leur table, jamais recopiés.
const SECTIONS = new Set(
	Array.from(
		(
			readFileSync(join(FRONT, 'src', 'lib', 'entites', 'types.ts'), 'utf8').match(
				/SECTIONS_LIBELLE[^{]*\{([^}]*)\}/,
			)?.[1] ?? ''
		).matchAll(/:\s*'([^']+)'/g),
		(m) => m[1],
	),
);
if (!SECTIONS.size) fautes.push('cas zéro : aucun nom de section lu dans `SECTIONS_LIBELLE`');
for (const rel of [...fichiersAtteints(racines, dependances)].sort()) {
	if (estCatalogueTraduit(rel)) continue;
	const source = readFileSync(parChemin.get(rel), 'utf8');
	zonesLues += 1;
	if (rel.endsWith('.svelte'))
		for (const e of texteEnDur(source))
			fautes.push(`${rel}:${e.ligne} : texte en dur dans une zone traduite — « ${e.texte} »`);
	if (rel.endsWith('.svelte'))
		for (const e of libellesParDefaut(source, SECTIONS))
			fautes.push(`${rel}:${e.ligne} : libellé par défaut en français — « ${e.texte} » (#3415)`);
	for (const e of toastsEnDur(source))
		fautes.push(`${rel}:${e.ligne} : toast écrit en dur dans une zone traduite — « ${e.texte} »`);
}

//  Les refus reconnus par leur code (`#lib/api/refus`) : chaque code existe au catalogue des
//  messages de l'API, qui le sert (#3297, #3300).
{
	const servis = JSON.parse(
		readFileSync(join(FRONT, '..', 'api', 'app', 'utils', 'messages_api.json'), 'utf8'),
	);
	const reconnus = valeur('src/lib/api/refus.ts', 'REFUS', true);
	for (const f of codesDeRefusInconnus(reconnus, servis.messages ?? {})) fautes.push(f);
	if (!Object.keys(reconnus).length) fautes.push('cas zéro : aucun code lu dans `#lib/api/refus`');

	//  Une traduction anglaise ne sert pas deux notions (#3358) : le site et l'API réunis,
	//  les apps recopiant les deux catalogues.
	const deLApi = pairesDeLApi(servis);
	if (!deLApi.length) fautes.push('cas zéro : aucune traduction lue dans `messages_api.json`');
	fautes.push(...fautesHomonymes([...Object.entries(fusion), ...deLApi], HOMONYMES_ADMIS));
}

if (renduAsynchrone(readFileSync(join(FRONT, 'vite.config.ts'), 'utf8')))
	fautes.push(
		'vite.config.ts : rendu serveur asynchrone — la langue d’une page vit dans l’état du ' +
			'module `#lib/i18n`, que deux rendus entrelacés se prendraient (lib-catalogue.renduAsynchrone)',
	);

//  Le cas zéro : un relevé vide ne se distingue pas d'une lecture ratée.
if (
	!lus ||
	!utilisees.length ||
	!Object.keys(fusion).length ||
	!zonesLues ||
	!Object.keys(glossaire).length
)
	fautes.push(
		`cas zéro : ${lus} fichier(s), ${utilisees.length} clé(s), ${Object.keys(fusion).length} ` +
			`traduction(s), ${zonesLues} fichier(s) de zone, ${Object.keys(glossaire).length} terme(s) lus`,
	);

if (fautes.length) {
	console.error('\n✗ Catalogue de traduction :\n');
	for (const f of fautes) console.error(`   ${f}`);
	console.error(
		'\n  La clé est le libellé français ; sa traduction vit dans `src/lib/i18n/en/<domaine>.ts`,' +
			'\n  ses termes de copropriété viennent du glossaire (`GET /glossaire`). Voir l’en-tête' +
			'\n  de `scripts/check-catalogue.mjs`.\n',
	);
	//  `process.exitCode`, jamais `process.exit(1)` : une sortie envoyée dans un tube
	//  s'écrit de façon asynchrone, et `exit` la coupait — 95 fautes lues sur 195 (#3300).
	process.exitCode = 1;
} else
	console.log(
		`✓ Catalogue : ${utilisees.length} emploi(s) de ${new Set(utilisees.map((u) => u.cle)).size} clé(s) ` +
			`dans ${lus} fichier(s), ${Object.keys(fusion).length} traduction(s) en ${Object.keys(domaines).length} ` +
			`domaine(s), ${zonesLues} fichier(s) de zone traduite sans texte en dur, glossaire de ` +
			`${Object.keys(glossaire).length} terme(s) respecté.`,
	);

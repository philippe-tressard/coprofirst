/**
 * Garde-fou : le manuel anglais tient le pas du français (#3339, chantier #3291).
 *
 * `docs/manuel-utilisateur.en.html` est la traduction de `docs/manuel-utilisateur.html`,
 * nœuds de texte traduits en place. Ce contrôle refuse :
 *
 *   1. un squelette qui diverge — une ancre, une balise, un `data-*`, la feuille de style
 *      ou un script qui n'est pas le même des deux côtés (`lib-manuel-anglais.mjs`) ;
 *   2. un bloc français changé sans que l'anglais le soit — la table
 *      `docs/manuel-utilisateur.en.empreintes.json` porte les empreintes des deux ;
 *   3. un bloc resté en français, ou plus long d'un tiers que son original ;
 *   4. une traduction que le glossaire a RETIRÉE (`api/app/contrat/glossaire.json`, la
 *      même règle que `lint:catalogue`) ;
 *   5. une maquette du menu dont les libellés ne sont pas ceux de l'interface anglaise
 *      (`CATALOGUE_EN`) — le français, lui, est tenu contre le code par `lint:manuel-menus`.
 *
 * Usage :
 *   npm run lint:manuel-anglais                          contrôler
 *   node scripts/check-manuel-anglais.mjs --ecrire       ranger les empreintes, une fois
 *                                                        les deux langues à jour
 *   node scripts/check-manuel-anglais.mjs --ecrire --sans-traduction '#bloc'
 *                                                        une retouche française sans effet
 *                                                        sur l'anglais, déclarée
 *   node scripts/check-manuel-anglais.mjs --selftest     éprouver le contrôle lui-même
 */
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { formesRetirees } from './lib-catalogue.mjs';
import {
	CORRESPONDANCES,
	attributsNonTraduits,
	blocs,
	blocsEnRetard,
	blocsNonTraduits,
	blocsTropLongs,
	ecartsDeSquelette,
	empreintesActuelles,
	jetons,
	libellesDesMaquettes,
	nouvelleTable,
	textesNonTraduits,
} from './lib-manuel-anglais.mjs';

const FRONT = join(dirname(fileURLToPath(import.meta.url)), '..');
const RACINE = join(FRONT, '..');
const FR = 'docs/manuel-utilisateur.html';
const EN = 'docs/manuel-utilisateur.en.html';
const TABLE = 'docs/manuel-utilisateur.en.empreintes.json';
const GLOSSAIRE = 'api/app/contrat/glossaire.json';

/** Les blocs dont le texte est le même dans les deux langues, voulu. */
const IDENTIQUES = {};

/**
 *  Les textes de trois mots ou plus écrits pareil dans les deux langues, voulus.
 *  La pastille de lecture est SERVIE en français, jusque dans l'interface anglaise : le
 *  manuel la montre telle que le site la rend (`test_manuel_pastilles_lecture.py`), ses
 *  libellés aussi (11/12/2026, ticket de la pastille traduite : voir #3339).
 */
const TEXTES_IDENTIQUES = {
	'Copro-bailleurs, Bailleurs, Locataires…': 'libellés de la pastille, servie en français',
};

/** Les balises dont les attributs traduisibles restent ceux du site : la pastille servie. */
const ATTRIBUTS_SERVIS = ['data-lecture'];

const args = process.argv.slice(2);
const lire = (chemin) => readFileSync(join(RACINE, chemin), 'utf8');

/** Toutes les fautes, hors maquettes (qui lisent le catalogue). PURE sur ses entrées. */
function fautes(htmlFr, htmlEn, rangees, glossaire) {
	const sortie = [];
	const jFr = jetons(htmlFr);
	const jEn = jetons(htmlEn);
	//  🔴 Cas zéro : deux documents vides auraient le même squelette.
	if (jFr.length < 200 || jEn.length < 200)
		return [`cas zéro : ${jFr.length} et ${jEn.length} jetons lus — ce contrôle ne mesure rien`];
	const { ecarts, inutiles } = ecartsDeSquelette(jFr, jEn);
	if (ecarts.length)
		sortie.push(
			'le squelette diverge (balises, ancres, attributs, style ou scripts) :\n    ' +
				ecarts.join('\n    '),
		);
	for (const c of inutiles)
		sortie.push(`la correspondance « ${c} » ne sert plus : la retirer de CORRESPONDANCES`);
	if (ecarts.length) return sortie; // les blocs ne se comparent que sur un même squelette

	const bFr = blocs(jFr);
	const bEn = blocs(jEn);
	for (const r of blocsEnRetard(rangees, empreintesActuelles(bFr, bEn)))
		sortie.push(`bloc ${r.cle} : ${r.motif}`);
	for (const cle of blocsNonTraduits(bFr, bEn, IDENTIQUES))
		sortie.push(`bloc ${cle} : resté en français (ou le déclarer dans IDENTIQUES)`);
	for (const { cle, ligne, texte } of textesNonTraduits(jFr, jEn, TEXTES_IDENTIQUES))
		sortie.push(`bloc ${cle}, ligne ${ligne} : « ${texte.slice(0, 60)} » resté en français`);
	const textesEn = new Set(jEn.filter((j) => j.type === 'texte').map((j) => j.texte.trim()));
	for (const t of Object.keys(TEXTES_IDENTIQUES))
		if (!textesEn.has(t))
			sortie.push(`« ${t} » ne figure plus dans l'anglais : le retirer de TEXTES_IDENTIQUES`);
	for (const { ligne, nom, valeur } of attributsNonTraduits(jFr, jEn, ATTRIBUTS_SERVIS))
		sortie.push(`ligne ${ligne} : ${nom}="${valeur.slice(0, 50)}" resté en français`);
	for (const { cle, fr, en } of blocsTropLongs(bFr, bEn))
		sortie.push(
			`bloc ${cle} : ${en} mots en anglais pour ${fr} en français — traduire, pas ajouter`,
		);
	for (const b of bEn) {
		const retirees = formesRetirees(b.texte, glossaire);
		if (retirees.length)
			sortie.push(`bloc ${b.cle} : « ${retirees.join(' », « ')} », retiré du glossaire`);
	}
	return sortie;
}

/** Les maquettes anglaises nomment les entrées comme l'interface anglaise. */
async function fautesDesMaquettes(htmlFr, htmlEn) {
	const { lecteur } = await import('./tables-clients.lecture.mjs');
	const valeur = lecteur((c) => readFileSync(join(FRONT, c), 'utf8'));
	const catalogue = valeur('src/lib/i18n/en/index.ts', 'CATALOGUE_EN', true);
	const fr = libellesDesMaquettes(htmlFr);
	const en = libellesDesMaquettes(htmlEn);
	if (fr.length < 10) return [`cas zéro : ${fr.length} libellé(s) de maquette lu(s)`];
	return fr
		.map((l, i) => ({
			attendu: catalogue[l] ?? `« ${l} » sans traduction au catalogue`,
			lu: en[i],
		}))
		.filter(({ attendu, lu }) => attendu !== lu)
		.map(
			({ attendu, lu }) => `maquette du menu : « ${lu} », l'interface anglaise dit « ${attendu} »`,
		);
}

function autotest(glossaire) {
	//  Le français, « traduit » par ses seules correspondances : un anglais sain, au texte près.
	const base = readFileSync(join(RACINE, FR), 'utf8');
	const traduit = base.replace(/(\s)([\w-]+)="([^"]*)"/g, (m, esp, nom, v) =>
		`${nom}=${v}` in CORRESPONDANCES ? `${esp}${nom}="${CORRESPONDANCES[`${nom}=${v}`]}"` : m,
	);
	const table = (fr, en) => empreintesActuelles(blocs(jetons(fr)), blocs(jetons(en)));
	const squelette = 'le squelette diverge';
	const cas = [
		['une ancre retirée', base, traduit.replace('id="affaire"', ''), squelette],
		['un data-* changé', base, traduit.replace('data-acces="cs"', 'data-acces="tous"'), squelette],
		['un style changé', base, traduit.replace('</style>', 'b{}</style>'), squelette],
		['un script changé', base, traduit.replace('</script>', ';</script>'), squelette],
		['une balise ajoutée', base, traduit.replace('<h3>', '<h3><em>x</em>'), squelette],
		[
			'une phrase française changée',
			base.replace('Le menu, écran par écran', 'Le menu, page par page'),
			traduit,
			'français changé, anglais non',
			table(base, traduit),
		],
		[
			'une forme retirée',
			base,
			traduit.replace('Mes lots &amp; accès</h3>', 'My fob</h3>'),
			'retiré du glossaire',
		],
		[
			'un bloc gonflé',
			base,
			traduit.replace('<h3>FAQ</h3>', `<h3>${'mot '.repeat(40)}</h3>`),
			'traduire, pas ajouter',
		],
	];
	//  Sur la vraie traduction : une phrase et un attribut oubliés en français.
	if (existsSync(join(RACINE, EN))) {
		const anglais = readFileSync(join(RACINE, EN), 'utf8');
		cas.push(
			[
				'une phrase oubliée',
				base,
				anglais.replace('>Read the FAQ<', '>Consulter la FAQ<'),
				'resté en français',
			],
			[
				'un attribut oublié',
				base,
				anglais.replace('aria-label="Menu button"', 'aria-label="Bouton du menu"'),
				'resté en français',
			],
		);
	}
	const ratees = cas
		.filter(
			([, fr, en, attendu, rangees]) =>
				!fautes(fr, en, rangees ?? table(fr, en), glossaire).some((f) => f.includes(attendu)),
		)
		.map(([nom]) => nom);
	//  Le cas sain : table à jour, aucune faute sinon « resté en français » (il n'est pas traduit).
	const saines = fautes(base, traduit, table(base, traduit), glossaire).filter(
		(f) => !f.includes('resté en français') && !f.includes('ne sert plus'),
	);
	if (ratees.length || saines.length) {
		console.error('❌ Autotest de lint:manuel-anglais :');
		for (const r of ratees) console.error(`   non détecté : ${r}`);
		for (const s of saines) console.error(`   faute sur le cas sain : ${s}`);
		process.exit(1);
	}
	console.log(`✓ Autotest : ${cas.length} défauts détectés, le cas sain passe.`);
}

const glossaire = JSON.parse(lire(GLOSSAIRE)).termes;
if (args.includes('--selftest')) {
	autotest(glossaire);
	process.exit(0);
}

if (!existsSync(join(RACINE, EN))) {
	console.error(
		`❌ ${EN} est absent : le manuel a deux versions, la française et l'anglaise (#3339).`,
	);
	process.exit(1);
}
const htmlFr = lire(FR);
const htmlEn = lire(EN);
const rangees = existsSync(join(RACINE, TABLE)) ? JSON.parse(lire(TABLE)) : {};

if (args.includes('--ecrire')) {
	const i = args.indexOf('--sans-traduction');
	const sans = i >= 0 ? args[i + 1].split(',') : [];
	const actuelles = empreintesActuelles(blocs(jetons(htmlFr)), blocs(jetons(htmlEn)));
	const { table, refus } = nouvelleTable(rangees, actuelles, sans);
	if (refus.length) {
		console.error(
			`❌ Le français a changé et l'anglais non, dans : ${refus.join(', ')}.\n` +
				'   Traduire ces blocs, ou déclarer une retouche sans effet sur l’anglais :\n' +
				`   --sans-traduction '${refus.join(',')}'`,
		);
		process.exit(1);
	}
	writeFileSync(join(RACINE, TABLE), JSON.stringify(table, null, '\t') + '\n');
	console.log(`✓ ${Object.keys(table).length} blocs rangés dans ${TABLE}.`);
	process.exit(0);
}

const toutes = [
	...fautes(htmlFr, htmlEn, rangees, glossaire),
	...(await fautesDesMaquettes(htmlFr, htmlEn)),
];
if (toutes.length) {
	console.error('\n❌ Le manuel anglais ne tient plus le pas du français :\n');
	for (const f of toutes) console.error(`   · ${f}`);
	console.error(
		'\nLe manuel se modifie dans les DEUX langues, dans le même lot (skill `user-manual`).\n' +
			'Une fois les deux à jour : `node scripts/check-manuel-anglais.mjs --ecrire`, puis\n' +
			'copier les deux vers `front/static/`.\n',
	);
	process.exit(1);
}
console.log(
	`✓ Manuel anglais : même squelette que le français, ${Object.keys(rangees).length} blocs à jour, ` +
		'glossaire respecté, maquettes à l’interface anglaise.',
);

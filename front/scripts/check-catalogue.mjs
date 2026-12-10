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
 *  6. du texte écrit en dur dans une ZONE TRADUITE (`ZONES`) — les lots suivants
 *     l'étendent écran par écran ;
 *  7. le rendu serveur asynchrone, qui mêlerait la langue de deux requêtes
 *     (`renduAsynchrone`).
 *
 * Les mots anglais d'interface restent refusés hors du catalogue (`lint:vocabulaire-ecran`) :
 * ses portes lisent un libellé — balisage, `toast(…)`, clé `t('…')` —, jamais la valeur
 * d'une entrée du catalogue.
 *
 * Lancer : node scripts/check-catalogue.mjs [--selftest]
 */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	appelsDeTraduction,
	casCatalogue,
	estCatalogueTraduit,
	fautesDuCatalogue,
	renduAsynchrone,
	texteEnDur,
} from './lib-catalogue.mjs';
import { lecteur } from './tables-clients.lecture.mjs';

const FRONT = fileURLToPath(new URL('../', import.meta.url));
const SOURCE = join(FRONT, 'src');
const CATALOGUE = 'src/lib/i18n/en';
const PUBLIE = `${CATALOGUE}/index.ts#CATALOGUE_EN`;
const GLOSSAIRE = join(FRONT, '..', 'api', 'app', 'contrat', 'glossaire.json');
const lire = (chemin) => readFileSync(join(FRONT, chemin), 'utf8');
const valeur = lecteur(lire);

/**
 * Les ZONES TRADUITES : tout ce qui s'y lit passe par `$t(…)`. Un dossier (`/` final)
 * couvre ses fichiers. Lot 4 : l'habillage commun et les écrans sans session ; les lots
 * 5 et 6 (#3300, #3301) ajoutent les leurs.
 */
const ZONES = [
	'routes/+layout.svelte',
	'routes/(app)/+layout.svelte',
	'routes/+error.svelte',
	'routes/auth/',
	'lib/components/Nav.svelte',
	'lib/components/PiedDePage.svelte',
	'lib/components/MajDisponible.svelte',
	'lib/components/BandeauInstallation.svelte',
	'lib/components/EnteteAuthentification.svelte',
	'lib/components/ChampMotDePasse.svelte',
	'lib/components/ChangementMotDePasse.svelte',
	'lib/components/PasswordStrength.svelte',
	'lib/components/LiensGuide.svelte',
	'lib/components/EncartAppIos.svelte',
	'lib/components/AiguillageCopropriete.svelte',
	'lib/components/ChoixLangue.svelte',
];

/**
 * Les appels à clé NON littérale admis, et la source de leurs clés possibles — lue,
 * jamais recopiée. Une déclaration qui ne sert plus fait échouer.
 */
const DYNAMIQUES = [
	{
		fichier: 'lib/components/Nav.svelte',
		raison:
			'le libellé de menu par défaut d’une page (`navLabel` de `#lib/pages`) ; ' +
			'celui qu’une copropriété a réécrit reste dans sa langue',
		cles: () =>
			[
				...readFileSync(join(SOURCE, 'lib', 'pages.ts'), 'utf8').matchAll(/navLabel:\s*'([^']+)'/g),
			].map((m) => m[1]),
	},
	{
		fichier: 'lib/components/PiedDePage.svelte',
		raison:
			'le libellé et l’infobulle des liens du pied de page (`ELEMENTS_PIED`, #lib/piedDePage)',
		cles: () =>
			valeur('src/lib/piedDePage.ts', 'ELEMENTS_PIED', true, ['[].lien.cible'])
				.filter((e) => e.lien)
				.flatMap((e) => [e.libelle, e.lien.infobulle].filter(Boolean)),
	},
	{
		fichier: 'lib/components/BandeauInstallation.svelte',
		raison:
			'le texte du bandeau « installation suspendue », écrit une fois (#lib/bandeaux-installation)',
		cles: () =>
			Object.values(valeur('src/lib/bandeaux-installation.ts', 'BANDEAU_SUSPENDUE', true)),
	},
	{
		fichier: 'routes/+error.svelte',
		raison:
			'le titre et la phrase d’une page d’erreur (#lib/erreur-page) ; un message propre ' +
			'à la route reste dans sa langue',
		cles: () =>
			[
				...Object.values(valeur('src/lib/erreur-page.ts', 'PAR_STATUT', false)),
				valeur('src/lib/erreur-page.ts', 'SERVEUR', false),
				valeur('src/lib/erreur-page.ts', 'DEMANDE', false),
			].flatMap((e) => [e.titre, e.phrase]),
	},
	{
		fichier: 'routes/auth/inscription/+page.svelte',
		raison: 'le libellé des profils offerts à l’inscription (`STATUTS_INSCRIPTION`, #lib/roles)',
		cles: () => {
			const attributs = valeur('src/lib/roles.ts', 'ATTRIBUTS_STATUT', true);
			return valeur('src/lib/roles.ts', 'STATUTS_INSCRIPTION', true).map(
				(s) => attributs[s].libelle,
			);
		},
	},
];

/** Une traduction égale à sa clé, voulue : la raison dit pourquoi. */
const IDENTIQUES = {
	FAQ: 'sigle employé tel quel en anglais',
	Notifications: 'même mot dans les deux langues',
	Menu: 'même mot dans les deux langues',
	Email: 'même mot dans les deux langues',
};

const cas = [];
function verifier(titre, obtenu, attendu) {
	const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
	cas.push({ titre, ok, obtenu, attendu });
	console.log(`  ${ok ? '✓' : '✗'} ${titre}`);
}

if (process.argv.includes('--selftest')) {
	casCatalogue(verifier);
	const echecs = cas.filter((c) => !c.ok);
	for (const c of echecs)
		console.error(
			`\n✗ ${c.titre}\n  attendu : ${JSON.stringify(c.attendu)}\n  obtenu  : ${JSON.stringify(c.obtenu)}`,
		);
	if (echecs.length) process.exit(1);
	console.log(`\n✓ selftest : ${cas.length} cas, tous vérifiés.`);
	process.exit(0);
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
for (const chemin of fichiers(SOURCE)) {
	const rel = relative(SOURCE, chemin).split(sep).join('/');
	if (estCatalogueTraduit(rel)) continue;
	lus += 1;
	const { cles, dynamiques: d } = appelsDeTraduction(readFileSync(chemin, 'utf8'));
	utilisees.push(...cles.map((c) => ({ fichier: rel, ...c })));
	dynamiques.push(...d.map((x) => ({ fichier: rel, ...x })));
}

const glossaire = JSON.parse(readFileSync(GLOSSAIRE, 'utf8')).termes;
fautes.push(
	...fautesDuCatalogue({
		utilisees,
		dynamiques,
		declarees: DYNAMIQUES.map((d) => ({ ...d, cles: d.cles() })),
		domaines,
		fusion,
		glossaire,
		identiques: IDENTIQUES,
	}),
);

//  Les zones traduites : chacune existe, et rien ne s'y lit en dur.
let zonesLues = 0;
for (const zone of ZONES) {
	const absolu = join(SOURCE, zone);
	if (!existsSync(absolu)) {
		fautes.push(`zone traduite « ${zone} » introuvable`);
		continue;
	}
	const liste = zone.endsWith('/')
		? fichiers(absolu).filter((f) => f.endsWith('.svelte'))
		: [absolu];
	for (const f of liste) {
		zonesLues += 1;
		const rel = relative(SOURCE, f).split(sep).join('/');
		for (const e of texteEnDur(readFileSync(f, 'utf8')))
			fautes.push(`${rel}:${e.ligne} : texte en dur dans une zone traduite — « ${e.texte} »`);
	}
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
	process.exit(1);
}
console.log(
	`✓ Catalogue : ${utilisees.length} emploi(s) de ${new Set(utilisees.map((u) => u.cle)).size} clé(s) ` +
		`dans ${lus} fichier(s), ${Object.keys(fusion).length} traduction(s) en ${Object.keys(domaines).length} ` +
		`domaine(s), ${zonesLues} fichier(s) de zone traduite sans texte en dur, glossaire de ` +
		`${Object.keys(glossaire).length} terme(s) respecté.`,
);

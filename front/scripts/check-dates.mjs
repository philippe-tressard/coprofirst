#!/usr/bin/env node
/**
 * Garde-fou : aucune date affichée ne doit dépendre du fuseau de l'appareil.
 *
 * `#lib/date.ts` fige `LOCALE = 'fr-FR'` et `TZ = 'Europe/Paris'` précisément pour
 * cela. Le 26/07/2026, deux contournements ont échappé à toute vérification :
 *
 *   1. `vite.config.ts` construisait l'horodatage du footer avec
 *      `new Date().toISOString()` — TOUJOURS en UTC → le footer annonçait « 08:48 »
 *      pour une mise en production faite à 10:48, sans mention du fuseau.
 *   2. `tableau-de-bord/+page.svelte` formatait les heures d'événement avec
 *      `toLocaleTimeString('fr-FR', …)` SANS `timeZone` → suivait le fuseau du
 *      navigateur, juste par coïncidence pour un résident en France.
 *
 * Le pendant Python (`api/tests/test_dates_fr.py`) ne scanne que `api/app/` : ces
 * deux cas étaient hors de sa portée. Ce script couvre le front, `vite.config.ts`
 * inclus — c'est là que se cachait le premier.
 *
 * Script Node sans dépendance (pas de vitest) : le projet n'a pas de lanceur de
 * tests front, et `front/Dockerfile` documente un build cassé par une résolution de
 * dépendance. Un contrôle de type lint ne justifie pas ce risque.
 *
 * RESTE AUTORISÉ :
 *   - `toISOString()` seul → sérialisation UTC des payloads d'API, c'est correct ;
 *     sa forme TRONQUÉE, `toISOString().slice(0, 10)`, est le jour UTC : elle est
 *     refusée par `scripts/check-jour-paris.mjs` (#2944), lancé avec celui-ci ;
 *   - `toLocaleString()` sur un NOMBRE → pas une date, et pas ce contrôle : un nombre
 *     ou une taille passe par `fmtNombre` / `fmtOctets` (`scripts/check-formats.mjs`,
 *     lancé avec celui-ci par `npm run lint:dates`) ;
 *   - tout appel épinglant explicitement `timeZone`.
 *
 * REFUSE AUSSI un helper de `#lib/date.ts` importé sous un autre nom (`fmtDateShort as
 * fmtDate`, `fmtDatetimeShort as fmt`, #3456) : voir `aliasDe`.
 *
 * Usage : npm run lint:dates   (exit 1 si violation)
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { plancherAtteint } from './lib-source-unique.mjs';

const RACINE = join(dirname(fileURLToPath(import.meta.url)), '..');

/** Porte légitimement la convention de fuseau : c'est la source de vérité. */
const EXEMPTS = new Set(['src/lib/date.ts']);

/**
 * `toLocaleDateString` / `toLocaleTimeString` / `Intl.DateTimeFormat` ne
 * s'appliquent QU'À des dates. `toLocaleString` n'est ciblé que précédé de
 * `new Date(...)`, car il sert aussi au formatage des nombres.
 */
const MOTIFS = [
	/\.toLocaleDateString\s*\(/,
	/\.toLocaleTimeString\s*\(/,
	/new\s+Intl\.DateTimeFormat\s*\(/,
	/new\s+Date\s*\([^)]*\)\s*\.toLocaleString\s*\(/,
];

const estCommentaire = (l) => {
	const t = l.trim();
	return t.startsWith('//') || t.startsWith('*') || t.startsWith('/*');
};

function collecter(dir, acc = []) {
	for (const e of readdirSync(dir)) {
		if (e === 'node_modules' || e === '.svelte-kit' || e === 'build') continue;
		const p = join(dir, e);
		if (statSync(p).isDirectory()) collecter(p, acc);
		else if (/\.(ts|js|mjs|svelte)$/.test(e)) acc.push(p);
	}
	return acc;
}

/**
 * 🔴 Une LOCALE écrite en dur (#3299, chantier bilingue) : la langue de l'interface se
 * choisit (`#lib/i18n`), et `#lib/date.ts` la lit à chaque appel. Un
 * `toLocaleDateString('fr-FR', { timeZone })` dans un écran épinglait le fuseau — ce
 * contrôle le laissait passer — et resterait français dans l'interface anglaise.
 */
const LOCALE_ECRITE = /\(\s*['"][a-z]{2}(?:-[A-Z]{2})?['"]/;

/** Une locale écrite, voulue — sa raison ; une entrée qui ne sert plus fait échouer. */
const LOCALES_ADMISES = {
	'vite.config.ts':
		'horodatage du build, recomposé par `formatToParts` en AAAA/MM/JJ-HH:MM : ' +
		'la locale n’y paraît pas, et le build n’a pas de langue',
};
const localesVues = new Set();

/** Les fautes d'un fichier, ligne par ligne. PURE. */
function fautesDe(lignes, rel) {
	const fautifs = [];
	lignes.forEach((ligne, i) => {
		if (estCommentaire(ligne)) return;
		if (!MOTIFS.some((m) => m.test(ligne))) return;
		const ou = `  ${rel}:${i + 1}\n      ${ligne.trim()}`;
		if (LOCALE_ECRITE.test(ligne)) {
			if (!(rel in LOCALES_ADMISES)) return fautifs.push(`${ou}\n      (locale écrite en dur)`);
			localesVues.add(rel);
		}
		// Options parfois écrites sur plusieurs lignes : on regarde en avant.
		const contexte = ligne + (lignes[i + 1] ?? '') + (lignes[i + 2] ?? '');
		if (/timeZone\s*:/.test(contexte)) return;
		fautifs.push(ou);
	});
	return fautifs;
}

/**
 * 🔴 Un helper de `#lib/date.ts` s'appelle sous son nom (#3456) : `fmtDateShort as fmtDate`
 * faisait lire « 2 avr. 2026 » là où l'écran rend « 10/04/2026 », et `as fmt` taisait le
 * format choisi. L'import se lit en entier (Prettier le coupe sur plusieurs lignes), qu'il
 * vienne de `#lib/date.ts` ou d'un chemin relatif vers `date.ts`.
 */
const IMPORT_DATE =
	/import\s+(?:type\s+)?\{([^}]*)\}\s*from\s*['"](?:#lib|\.{1,2}(?:\/[\w.-]+)*)\/date\.ts['"]/g;
const ALIAS_HELPER = /\b(fmt\w+)\s+as\s+(\w+)/g;

/** Les helpers exportés par `#lib/date.ts` : un alias qui porte l'un de ces noms trompe. */
const HELPERS_DATE = new Set(
	[
		...readFileSync(join(RACINE, 'src/lib/date.ts'), 'utf-8').matchAll(/^export function (\w+)/gm),
	].map((m) => m[1]),
);

/** Les alias d'un fichier, sur son texte entier. PURE (les helpers sont passés). */
function aliasDe(texte, rel, helpers = HELPERS_DATE) {
	const fautifs = [];
	for (const imp of texte.matchAll(IMPORT_DATE)) {
		const debut = imp.index + imp[0].indexOf('{') + 1;
		for (const a of imp[1].matchAll(ALIAS_HELPER)) {
			const ligne = texte.slice(0, debut + a.index).split('\n').length;
			const homonyme = helpers.has(a[2]) ? ` — homonyme d'un autre helper, au rendu différent` : '';
			fautifs.push(`  ${rel}:${ligne}\n      ${a[0]}${homonyme}`);
		}
	}
	return fautifs;
}

function analyser(chemins) {
	const fautifs = [];
	const alias = [];
	for (const p of chemins) {
		const rel = relative(RACINE, p).replace(/\\/g, '/');
		if (EXEMPTS.has(rel)) continue;
		const texte = readFileSync(p, 'utf-8');
		fautifs.push(...fautesDe(texte.split('\n'), rel));
		alias.push(...aliasDe(texte, rel));
	}
	return { fautifs, alias };
}

if (process.argv.includes('--selftest')) {
	const n = (ligne) => fautesDe([ligne], 'x.svelte').length;
	const helpers = new Set(['fmtDate', 'fmtDateShort']);
	/** Les alias refusés ; avec `mot`, seuls ceux dont le message le porte. */
	const a = (texte, mot = '') =>
		aliasDe(texte, 'x.svelte', helpers).filter((f) => f.includes(mot)).length;
	const cas = [
		['sans fuseau, refusé', n("\t{new Date(d).toLocaleDateString('fr-FR')}"), 1],
		[
			'locale en dur, même épinglée, refusée',
			n("\td.toLocaleTimeString('fr-FR', { timeZone: TZ })"),
			1,
		],
		[
			'locale anglaise en dur, refusée',
			n("\tnew Intl.DateTimeFormat('en-GB', { timeZone: TZ })"),
			1,
		],
		[
			'la locale de la langue et le fuseau, admis',
			n('\td.toLocaleDateString(LOCALE, { timeZone: TZ })'),
			0,
		],
		['un commentaire ne compte pas', n("\t// toLocaleDateString('fr-FR')"), 0],
		[
			'alias simple d’un helper de date, refusé',
			a("\timport { fmtDatetimeShort as fmt } from '#lib/date.ts';"),
			1,
		],
		[
			'alias homonyme d’un autre helper, refusé et nommé',
			a("\timport { fmtDateShort as fmtDate } from '#lib/date.ts';", 'homonyme'),
			1,
		],
		[
			'alias dans un import sur plusieurs lignes ou relatif, refusés',
			a("import {\n\tjourIso,\n\tfmtDateLong as d,\n} from '#lib/date.ts';") +
				a("import { fmtTime as t } from './date.ts';"),
			2,
		],
		['import sans alias, admis', a("\timport { fmtDate, fmtDateShort } from '#lib/date.ts';"), 0],
		['alias hors de date.ts, admis', a("\timport { fmtMontant as m } from '#lib/utils.ts';"), 0],
	];
	let ko = 0;
	for (const [titre, obtenu, attendu] of cas) {
		const ok = obtenu === attendu;
		if (!ok) ko = 1;
		console.log(
			`  ${ok ? '✓' : '✗'} ${titre}${ok ? '' : ` (obtenu ${obtenu}, attendu ${attendu})`}`,
		);
	}
	process.exit(ko);
}

const lus = collecter(join(RACINE, 'src'));
if (!plancherAtteint('lint:dates', lus.length, 100)) process.exit(1);
const cibles = [...lus, join(RACINE, 'vite.config.ts')];
const { fautifs, alias } = analyser(cibles);
for (const rel of Object.keys(LOCALES_ADMISES))
	if (!localesVues.has(rel))
		fautifs.push(`  ${rel}\n      (LOCALES_ADMISES : l'entrée ne sert plus — la retirer)`);

if (alias.length > 0)
	console.error(
		`\n✗ ${alias.length} helper(s) de #lib/date.ts importé(s) sous un autre nom :\n\n` +
			alias.join('\n') +
			`\n\n  Appeler chaque helper sous son nom (\`fmtDateShort(d)\`, jamais` +
			`\n  \`fmtDateShort as fmtDate\`) : le nom dit le rendu (#3456).\n`,
	);
if (fautifs.length > 0) {
	console.error(
		`\n✗ ${fautifs.length} formatage(s) de date sans fuseau épinglé ou à locale écrite :\n\n` +
			fautifs.join('\n') +
			`\n\n  Utiliser les helpers de #lib/date.ts (fmtDate, fmtDateLong, fmtTime,` +
			`\n  fmtDatetime, fmtMonthYear…), qui lisent la langue de l'interface et figent Europe/Paris.` +
			`\n  Si le formatage est légitimement spécifique, épingler` +
			`\n  \`timeZone: 'Europe/Paris'\` explicitement dans les options.\n`,
	);
}
if (fautifs.length + alias.length > 0) process.exit(1);

console.log(
	`✓ ${cibles.length} fichiers analysés — aucun formatage de date sans fuseau épinglé, aucun helper aliasé.`,
);

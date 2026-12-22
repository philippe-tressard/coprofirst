#!/usr/bin/env node
/**
 * Le manuel dit-il, PAR PROFIL, ce que le code réserve ? (24/09/2026)
 *
 * `check-manuel-menus` vérifie qui voit une ENTRÉE du menu. Il laissait passer
 * « Tout le monde » sur Résidence, alors que son carnet d'entretien est fermé
 * aux locataires — signalé à l'écran par l'utilisateur : « les locataires n'ont
 * pas accès à tout ». Ce contrôle-ci descend d'un cran, et vérifie trois tables
 * que le manuel recopie forcément, faute de pouvoir les lire :
 *
 * 1. **Les onglets réservés** (`reserve:` dans `pages.ts`) : la carte de la page
 *    porte `data-onglet="<id>" data-reserve="<valeur>"`. Une réserve que le
 *    manuel annonce sans que `pages.ts` la porte doit être DÉCLARÉE ci-dessous,
 *    avec la ligne du code qui l'applique — et échoue si cette ligne disparaît.
 * 2. **Les sections d'une affaire, vues du résident** : la table du chapitre
 *    « Ouvrir une affaire » suit `SECTIONS_ORDRE`, dit « conseil » là où la
 *    déclaration `TICKET` éteint la section pour un résident, ne dit
 *    « obligatoire » que d'une section `requis` — et son titre, s'il compte les
 *    sections, dit le compte de `SECTIONS_ORDRE` (#1541).
 * 3. **Les catégories qu'un résident choisit** : celles de `CATEGORIES_TICKET`
 *    sans `reserveCS`, ni plus ni moins — et le README, de même rang, ne les
 *    énumère ni ne les compte : il renvoie au manuel (#1540).
 *
 * Il lit des ATTRIBUTS, jamais la prose (même raison que `check-manuel-menus`).
 *
 * Usage : npm run lint:manuel-profils   (`--selftest` : ses décisions, #3452)
 */
import { existsSync, readFileSync } from 'node:fs';
import { motifNombre, valeurNombre } from './lib-nombres-fr.mjs';
import { echapperMotif } from './lib-balises.mjs';

const RACINE = new URL('../', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const lire = (chemin) => readFileSync(`${RACINE}${chemin}`, 'utf8');

const manuel = lire('../docs/manuel-utilisateur.html');
const pages = lire('src/lib/pages.ts');
const types = lire('src/lib/entites/types.ts');
const ticket = lire('src/lib/entites/ticket.ts');
const categories = lire('src/lib/tickets-categories.ts');

const erreurs = [];

/** Les réserves que le manuel annonce et que `pages.ts` ne porte pas : la page
 *  les applique elle-même. Chacune nomme la ligne qui le prouve. */
const RESERVES_ECRITES_DANS_LA_PAGE = {
	'/mon-lot#location': {
		reserve: 'bailleur',
		fichier: 'src/routes/(app)/mon-lot/+page.svelte',
		//  Le bailleur, ou l'ancien bailleur qui relit ses baux — le conseil n'y est plus (#3918).
		preuve: '$: peutGererLocation = $isBailleur || ($isResident && bauxTermines.length > 0);',
	},
};

// ── Les décisions, PURES (#3452) ────────────────────────────────────────────

/** Les cartes d'écran du manuel : `data-page` → leur balisage. */
const cartesDuManuel = (html) =>
	new Map(
		[
			...html.matchAll(
				/<div class="ecran-card" data-page="([^"]+)"[\s\S]*?(?=<div class="ecran-card"|<\/section>)/g,
			),
		].map((m) => [m[1], m[0]]),
	);

/** Les onglets réservés de `pages.ts` : `href#id` → la réserve. */
function reservesDePages(source) {
	const attendues = new Map();
	for (const bloc of source.split(/^\t\{$/m)) {
		const href = bloc.match(/^\t\thref: '([^']+)',$/m)?.[1];
		if (!href) continue;
		for (const onglet of bloc.split(/^\t\t\t\{$/m)) {
			const id = onglet.match(/^\t\t\t\tid: '([^']+)',$/m)?.[1];
			const reserve = onglet.match(/^\t\t\t\treserve: '([^']+)',$/m)?.[1];
			if (id && reserve) attendues.set(`${href}#${id}`, reserve);
		}
	}
	return attendues;
}

/** 1. Les réserves : celles du code annoncées par le manuel, et réciproquement. */
function ecartsReserves(attendues, cartes, declarees, preuveTenue) {
	const ecarts = [];
	for (const [cle, reserve] of attendues) {
		const [href, id] = cle.split('#');
		const carte = cartes.get(href) ?? '';
		if (!carte.includes(`data-onglet="${id}" data-reserve="${reserve}"`)) {
			ecarts.push(
				`${cle} est réservé « ${reserve} » dans pages.ts ; la carte ${href} du manuel ne le dit pas`,
			);
		}
	}
	for (const [href, carte] of cartes) {
		for (const m of carte.matchAll(/data-onglet="([^"]+)" data-reserve="([^"]+)"/g)) {
			const cle = `${href}#${m[1]}`;
			if (attendues.get(cle) === m[2]) continue;
			const declaree = declarees[cle];
			if (!declaree || declaree.reserve !== m[2]) {
				ecarts.push(`le manuel annonce ${cle} réservé « ${m[2]} », et rien ne le déclare`);
			} else if (!preuveTenue(declaree)) {
				ecarts.push(
					`${cle} : la preuve déclarée a disparu de ${declaree.fichier} — la réserve a-t-elle changé ?`,
				);
			}
		}
	}
	return ecarts;
}

/**
 * 2. Les sections vues du résident : l'ordre de la table du manuel, le nombre que son
 * titre annonce, et ce qu'il dit de chacune face à la déclaration de `TICKET`.
 */
function ecartsSections({ lignes, ordre, declarations, titreTable }) {
	const ecarts = [];
	if (lignes.map(([id]) => id).join(',') !== ordre.join(',')) {
		ecarts.push(`la table des sections du manuel ne suit pas SECTIONS_ORDRE (${ordre.join(', ')})`);
	}
	for (const m of titreTable.matchAll(new RegExp(motifNombre(), 'giu'))) {
		if (valeurNombre(m[1]) !== ordre.length) {
			ecarts.push(
				`le titre de la table des sections, « ${titreTable} », annonce ${m[1]} : SECTIONS_ORDRE en compte ${ordre.length}`,
			);
		}
	}
	for (const [id, pourLeResident] of lignes) {
		const d = declarations.get(id);
		if (!d) continue;
		if (d.conseil && pourLeResident !== 'conseil') {
			ecarts.push(
				`section ${id} : éteinte pour un résident dans TICKET, le manuel dit « ${pourLeResident} »`,
			);
		}
		if (pourLeResident === 'obligatoire' && !d.requis) {
			ecarts.push(`section ${id} : le manuel la dit obligatoire, TICKET ne la déclare pas requise`);
		}
	}
	return ecarts;
}

/** 3 bis. Le README n'énumère ni ne compte les catégories (#1540). */
function ecartsReadme(readme, libellesCat) {
	const ecarts = [];
	const motifsLibelles = libellesCat.map(
		(l) => new RegExp(`(?<![\\p{L}])${echapperMotif(l)}(?![\\p{L}])`, 'u'),
	);
	readme.split(/\r?\n/).forEach((ligne, i) => {
		const nommes = libellesCat.filter((_, k) => motifsLibelles[k].test(ligne));
		if (nommes.length >= 3) {
			ecarts.push(
				`README.md:${i + 1} énumère des catégories (${nommes.join(', ')}) — renvoyer au chapitre ` +
					'« Ouvrir une affaire » du manuel, qui est tenu par ce contrôle (#1540)',
			);
		}
		for (const m of ligne.matchAll(new RegExp(`${motifNombre()}[*_]*\\s+catégories\\b`, 'giu'))) {
			ecarts.push(
				`README.md:${i + 1} compte des catégories (« ${m[0]} ») — juste ou faux, ce nombre se périme (#1540)`,
			);
		}
	});
	return ecarts;
}

/** Les sections déclarées dans `TICKET` : `id` → requise ? éteinte pour un résident ? */
function declarationsSections(source) {
	const declarations = new Map();
	for (const bloc of source.split(/^\t\t\{$/m)) {
		const id = bloc.match(/^\t\t\tid: '(\w+)',$/m)?.[1];
		if (!id) continue;
		declarations.set(id, {
			requis: /^\t\t\trequis: true,$/m.test(bloc),
			conseil: /inactivePour: \{[^}]*?^\t\t\t\tresident:/ms.test(bloc),
		});
	}
	return declarations;
}

/** `CATEGORIES_TICKET` : les catégories qu'un résident choisit (sans `reserveCS`), et tous les libellés. */
function categoriesDuCode(source) {
	const table = source.slice(source.indexOf('export const CATEGORIES_TICKET'));
	const blocs = table
		.slice(0, table.indexOf('\n];'))
		.split(/\n\t\{/)
		.slice(1);
	return {
		ouvertes: blocs
			.filter((b) => !/reserveCS: true/.test(b))
			.map((b) => b.match(/value: '(\w+)'/)?.[1])
			.filter(Boolean),
		libelles: blocs.map((b) => b.match(/label: '([^']+)'/)?.[1]).filter(Boolean),
	};
}

/** 3. Les catégories que le manuel annonce au résident : ni plus ni moins que le code. */
const ecartsCategories = (annoncees, ouvertes) =>
	[...annoncees].sort().join(',') === [...ouvertes].sort().join(',')
		? []
		: [`catégories d'un résident : le manuel en annonce [${annoncees}], le code [${ouvertes}]`];

/** Les gestes d'une rangée d'actions : `aria-label` en clair ou traduit (`{$t('…')}`, #3300) — la clé est le libellé français. */
const gestesDeRangee = (source) =>
	[...source.matchAll(/aria-label=(?:"([^"{]+)"|\{\s*\$t\(\s*'([^']+)'\s*\)\s*\})/g)].map(
		(m) => m[1] ?? m[2],
	);

/** 4. Les icônes d'une carte que le manuel ne documente pas. */
const gestesNonDocumentes = (gestesCode, gestesManuel) =>
	[...gestesCode]
		.filter((g) => !gestesManuel.has(g))
		.map(
			(g) => `l'icône « ${g} » d'une carte n'est pas documentée dans « Les icônes d'une carte »`,
		);

if (process.argv.includes('--selftest')) {
	const { autotestManuelProfils } = await import('./check-manuel-profils.selftest.mjs');
	autotestManuelProfils({
		cartesDuManuel,
		reservesDePages,
		ecartsReserves,
		ecartsSections,
		ecartsReadme,
		gestesNonDocumentes,
		declarationsSections,
		categoriesDuCode,
		ecartsCategories,
		gestesDeRangee,
	});
}

// ── 1. Les onglets réservés ─────────────────────────────────────────────────
const cartes = cartesDuManuel(manuel);
if (cartes.size < 5) {
	console.error(
		`✗ Cas zéro : ${cartes.size} carte(s) d'écran lue(s) dans le manuel — le motif a dérivé.`,
	);
	process.exit(1);
}

const attendues = reservesDePages(pages);
if (attendues.size === 0) {
	console.error('✗ Cas zéro : aucun onglet réservé lu dans pages.ts — le motif a dérivé.');
	process.exit(1);
}

erreurs.push(
	...ecartsReserves(
		attendues,
		cartes,
		RESERVES_ECRITES_DANS_LA_PAGE,
		(d) => existsSync(`${RACINE}${d.fichier}`) && lire(d.fichier).includes(d.preuve),
	),
);

// ── 2. Les sections, vues du résident ───────────────────────────────────────
const ordre = [
	...types.match(/SECTIONS_ORDRE[^=]*=\s*\[([\s\S]*?)\];/)[1].matchAll(/'(\w+)'/g),
].map((m) => m[1]);
const declarations = declarationsSections(ticket);
const lignes = [...manuel.matchAll(/data-section-affaire="(\w+)" data-resident="([\w-]+)"/g)].map(
	(m) => [m[1], m[2]],
);
if (ordre.length < 10 || declarations.size < 10) {
	console.error(
		`✗ Cas zéro : ${ordre.length} section(s) dans l'ordre, ${declarations.size} déclarée(s) — le motif a dérivé.`,
	);
	process.exit(1);
}
//  Le TITRE de la table compte les sections (« Les quatorze sections du
//  formulaire ») : le manuel s'adresse au résident et ne peut pas renvoyer à
//  `SECTIONS_ORDRE`, son nombre est donc légitime — mais rien ne le relisait.
//  La table, elle, était tenue : une quinzième section l'aurait fait rougir ici,
//  et le titre serait resté à « quatorze » sans un mot (#1541). Il est lu au
//  `<h3>` qui précède la première ligne marquée, jamais dans la prose.
const debutTable = manuel.indexOf('data-section-affaire=');
const titreTable = [...manuel.slice(0, debutTable).matchAll(/<h3>([^<]*)<\/h3>/g)].at(-1)?.[1];
if (!titreTable) {
	console.error(
		'✗ Cas zéro : aucun <h3> avant la table des sections du manuel — le motif a dérivé.',
	);
	process.exit(1);
}
erreurs.push(...ecartsSections({ lignes, ordre, declarations, titreTable }));

// ── 3. Les catégories d'un résident ─────────────────────────────────────────
const { ouvertes, libelles: libellesCat } = categoriesDuCode(categories);
const annoncees = [...manuel.matchAll(/data-categorie="(\w+)"/g)].map((m) => m[1]);
if (ouvertes.length < 5) {
	console.error(
		`✗ Cas zéro : ${ouvertes.length} catégorie(s) ouverte(s) lue(s) — le motif a dérivé.`,
	);
	process.exit(1);
}
erreurs.push(...ecartsCategories(annoncees, ouvertes));

//  3 bis. Le README ne les ÉNUMÈRE pas (#1540, 02/10/2026).
//
//  🔴 Le README annonçait « Huit catégories », Étude & travaux ouverte aux
//  résidents — fausse depuis #1098 (23/09/2026), quand le manuel, lui, était
//  tenu ici. Deux documents de même rang (`user-manual`) se contredisaient sur
//  un DROIT, et seul le manuel avait un contrôle. Plutôt que d'exiger du README
//  une seconde copie exacte, on lui refuse la copie : il renvoie au chapitre
//  « Ouvrir une affaire », que ce point-ci tient déjà.
//
//  Une ligne du README (une ligne = un module) qui nomme TROIS libellés de
//  `CATEGORIES_TICKET` ou plus est une énumération ; en citer un ou deux pour
//  dire autre chose — « une affaire neuve (Étude & travaux) », le filtre
//  « Actualité » — reste permis. Et aucun nombre de catégories, juste ou faux.
const readme = lire('../README.md');
if (libellesCat.length < 5 || !readme.includes('##')) {
	console.error(
		`✗ Cas zéro : ${libellesCat.length} libellé(s) de catégorie lu(s), README illisible — le motif a dérivé.`,
	);
	process.exit(1);
}
erreurs.push(...ecartsReadme(readme, libellesCat));

// ── 4. Les icônes d'une carte (24/09/2026) ─────────────────────────────────
//  Chaque bouton des rangées d'actions porte un `aria-label` littéral ; le
//  chapitre « Les icônes d'une carte » doit le documenter (`data-geste`). Une
//  icône ajoutée à une carte sans passer par le manuel échoue ici.
const gestesManuel = new Set([...manuel.matchAll(/data-geste="([^"]+)"/g)].map((m) => m[1]));
const rangees = [
	'src/lib/components/ActionsTicket.svelte',
	'src/lib/components/ActionsActualite.svelte',
];
const gestesCode = new Set(rangees.flatMap((f) => gestesDeRangee(lire(f))));
if (gestesCode.size < 3) {
	console.error(
		`✗ Cas zéro : ${gestesCode.size} geste(s) lu(s) dans les rangées d'actions — le motif a dérivé.`,
	);
	process.exit(1);
}
erreurs.push(...gestesNonDocumentes(gestesCode, gestesManuel));

if (erreurs.length > 0) {
	console.error(
		'✗ Le manuel et le code ne disent pas la même chose de ce que voit chaque profil :',
	);
	for (const e of erreurs) console.error(`    ${e}`);
	process.exit(1);
}
console.log(
	`✓ Manuel par profil : ${attendues.size} onglet(s) réservé(s), ${lignes.length} section(s), ` +
		`${ouvertes.length} catégorie(s) — conformes au code.`,
);

#!/usr/bin/env node
/**
 *  Ce que les profils WebKit jouent, et ce qu'un spec lit de son profil et de
 *  l'heure — trois volets (#2640, 11/11/2026 ; #3447, 14/12/2026).
 *
 *  ## 1. Un test qui mesure le défilement de la page porte `@mise-en-page`
 *
 *  La CI ne jouait que Chromium. Le 10/11, la liste des heures de la sauvegarde
 *  faisait 22 px sous Safari contre 37 pour son voisin (#2639) : le spec passait
 *  sous Chromium, échouait sous WebKit, et c'est l'auteur qui l'a vu à l'écran.
 *  Les profils `webkit-bureau` et `webkit-mobile` ne jouent que les tests
 *  étiquetés (`e2e/mise-en-page.ts`) : un test de mise en page neuf qui
 *  oublierait l'étiquette ne serait joué que sous Chromium, sans un mot.
 *
 *  Refusé : un appel à `attendreSansDefilementHorizontal` (`e2e/defilement.ts`,
 *  la seule mesure du défilement de la page, `lint:defilement`) dans un test dont
 *  le titre ne finit pas par l'étiquette. Les autres mesures de mise en page —
 *  hauteurs, cibles tactiles — s'étiquettent à la main : elles n'ont pas d'aide
 *  unique à reconnaître.
 *
 *  ## 2. Le profil se lit par ce qu'il émule, jamais par son nom
 *
 *  `test.skip(info.project.name !== 'bureau', …)` : sous `webkit-bureau`, le nom
 *  diffère, et le test étiqueté `@mise-en-page` était SAUTÉ sous les deux profils
 *  WebKit — l'étiquette promettait Safari, le nom le retirait (#3447, vu dans le
 *  journal de la CI de `main`, un `-` par profil). Le profil se lit par
 *  `info.project.use.isMobile` (la mise en page du téléphone) ou `hasTouch` (le
 *  pointeur grossier, `pointer: coarse`). Refusé : `project.name` hors du seul
 *  usage déclaré — nommer une capture : `${test.info().project.name}` dans le
 *  chemin d'un `.png` —, dans tout fichier de `e2e/`.
 *
 *  ## 3. L'heure, côté Node, vient de `maintenant()`
 *
 *  `E2E_AVANCE_JOURS` avance l'horloge des pages (`e2e/horloge.ts`, #3306) ;
 *  `Date.now()` et `new Date()` lus par le spec lui-même restent à l'heure du
 *  poste, et le spec mesure deux ans d'écart au lieu de ce qu'il annonce. Refusés
 *  dans un spec, hors du code joué dans le navigateur (`evaluate`, `evaluateAll`,
 *  `evaluateHandle`, `addInitScript`, `waitForFunction`), hors des formes
 *  déclarées dans `HEURE_REELLE`, chacune avec sa raison. `new Date(x)` reste
 *  libre : la date vient de `x`.
 *
 *  Lancer : node scripts/check-e2e-mise-en-page.mjs [--selftest]
 */
import { ligneDe } from './lib-balises.mjs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { controler, rejouerAttendus } from './lib-source-unique.mjs';

const ETIQUETTE = '@mise-en-page';
const MESURE = /attendreSansDefilementHorizontal\(/g;
const DEBUT_DE_TEST = /(?<![\w.])test\(\s*/g;

/** Le titre littéral qui commence à `i` (guillemet, apostrophe ou accent grave), sans ses délimiteurs. */
function titreA(texte, i) {
	const q = texte[i];
	if (!`'"\``.includes(q)) return null;
	for (let j = i + 1; j < texte.length; j++) {
		if (texte[j] === '\\') j++;
		else if (texte[j] === q) return texte.slice(i + 1, j);
	}
	return null;
}

/** Les lignes des mesures dont le test englobant n'est pas étiqueté. PURE. */
export function mesuresNonEtiquetees(source) {
	const texte = neutraliserCommentaires(source);
	const fautes = [];
	for (const m of texte.matchAll(MESURE)) {
		const avant = texte.slice(0, m.index);
		//  La définition et l'import de l'aide ne sont pas des mesures.
		if (/(function\s+|import\s*\{[^}]*|import\s+type\s*\{[^}]*)$/.test(avant)) continue;
		const debuts = [...avant.matchAll(DEBUT_DE_TEST)];
		const dernier = debuts.at(-1);
		const titre = dernier ? titreA(texte, dernier.index + dernier[0].length) : null;
		if (titre?.trimEnd().endsWith(ETIQUETTE)) continue;
		fautes.push(avant.split('\n').length);
	}
	return fautes;
}

/** L'ouverture d'un appel dont les arguments sont joués DANS le navigateur. */
const APPEL_NAVIGATEUR =
	/\.(?:evaluate|evaluateAll|evaluateHandle|addInitScript|waitForFunction)\s*$/;

/** Devant un `/`, ce qui en fait une division : une valeur (nom, nombre, `)`, `]`), hors mot-clé. */
const AVANT_DIVISION = /[\w$)\]]\s*$/;
const MOT_CLE_AVANT_REGEX =
	/(?:^|[^\w$.])(?:return|typeof|case|in|of|await|yield|void|delete|throw)\s*$/;

/** L'indice de fin d'une expression régulière littérale ouverte en `i`. */
function finDeRegex(source, i) {
	let classe = false;
	for (let j = i + 1; j < source.length && source[j] !== '\n'; j++) {
		if (source[j] === '\\') j++;
		else if (source[j] === '[') classe = true;
		else if (source[j] === ']') classe = false;
		else if (source[j] === '/' && !classe) return j;
	}
	return source.length;
}

/**
 * Les plages d'une source TypeScript : `muettes`, ce qui n'est pas du code — chaînes,
 * expressions régulières, commentaires (le code d'un `${…}` en est) — et
 * `navigateur`, le PREMIER argument des appels joués dans la page — la fonction ; les
 * suivants sont calculés par Node (`page.evaluate((t) => …, Date.now())`). Chaque
 * plage est `[debut, fin]`, bornes comprises. `ouverts` : ce qui reste ouvert à la
 * fin ; non nul, l'analyse est fausse et le contrôle INCONNU. PURE.
 *
 * Le balayeur lit la source BRUTE et reconnaît lui-même les commentaires :
 * `neutraliserCommentaires` ne voit pas les chaînes, et un `//` dans l'une d'elles
 * (`'…AAAAP///yH5…'`, `images-protegees.spec.ts`) blanchissait la fin de sa ligne,
 * parenthèse fermante comprise.
 */
export function plagesDuTexte(source) {
	const muettes = [];
	const navigateur = [];
	const pile = [];
	const jusqua = (debut, fin) => {
		muettes.push([debut, fin]);
		return fin;
	};
	let i = 0;
	while (i < source.length) {
		const c = source[i];
		const haut = pile.at(-1);
		if (haut?.genre === 'gabarit') {
			if (c === '\\') i++;
			else if (c === '`') {
				jusqua(haut.debut, i);
				pile.pop();
			} else if (c === '$' && source[i + 1] === '{') {
				jusqua(haut.debut, i - 1);
				pile.push({ genre: '${' });
				i++;
			}
		} else if (c === "'" || c === '"') {
			let j = i + 1;
			while (j < source.length && source[j] !== c && source[j] !== '\n')
				j += source[j] === '\\' ? 2 : 1;
			i = jusqua(i, j);
		} else if (c === '/' && source[i + 1] === '/') {
			const j = source.indexOf('\n', i);
			i = jusqua(i, j < 0 ? source.length : j);
		} else if (c === '/' && source[i + 1] === '*') {
			const j = source.indexOf('*/', i + 2);
			i = jusqua(i, j < 0 ? source.length : j + 1);
		} else if (c === '/') {
			const avant = source.slice(Math.max(0, i - 40), i);
			if (MOT_CLE_AVANT_REGEX.test(avant) || !AVANT_DIVISION.test(avant))
				i = jusqua(i, finDeRegex(source, i));
		} else if (c === '`') pile.push({ genre: 'gabarit', debut: i });
		else if (c === '{' || c === '[') pile.push({ genre: c });
		else if (c === ']' && haut?.genre === '[') pile.pop();
		else if (c === ',' && haut?.navigateur && haut.virgule === undefined) haut.virgule = i;
		else if (c === '}') {
			if (haut?.genre === '{') pile.pop();
			else if (haut?.genre === '${') {
				pile.pop();
				pile.at(-1).debut = i + 1;
			}
		} else if (c === '(') {
			const avant = source.slice(Math.max(0, i - 40), i);
			pile.push({ genre: '(', debut: i, navigateur: APPEL_NAVIGATEUR.test(avant) });
		} else if (c === ')' && haut?.genre === '(') {
			if (haut.navigateur) navigateur.push([haut.debut, haut.virgule ?? i]);
			pile.pop();
		}
		i++;
	}
	return { muettes, navigateur, ouverts: pile.length };
}

const dans = (plages, k) => plages.some(([a, b]) => a <= k && k <= b);

/** Les plages d'un fichier ; une analyse qui ne se referme pas est une ERREUR, jamais un ✓. */
function plagesSures(source, chemin) {
	const plages = plagesDuTexte(source);
	if (plages.ouverts)
		throw new Error(
			`${chemin || 'source'} : ${plages.ouverts} ouverture(s) jamais refermée(s) — analyse INCONNUE, le balayeur de check-e2e-mise-en-page.mjs est à corriger.`,
		);
	return plages;
}

/** Le profil lu par son nom : `project.name`, `project?.name`, `project['name']`, `{ name } = ….project`. */
const NOM_DU_PROFIL =
	/\bproject\s*(?:\??\.\s*name\b|\[\s*['"]name['"]\s*\])|\{[^{}]*\bname\b[^{}]*\}\s*=\s*[\w.()]*\bproject\b/g;

/** Le seul usage admis : `${test.info().project.name}` (ou `${info.…}`) dans le chemin d'un `.png`. */
const AVANT_CAPTURE = /\$\{\s*(?:test\.info\(\)|\w+)\s*\.\s*$/;
const APRES_CAPTURE = /^\s*\}[^`\n]*\.png`/;

/** Les lignes où le profil est lu par son nom, hors nom de capture. PURE. */
export function profilsLusParLeurNom(source, chemin = '') {
	const { muettes } = plagesSures(source, chemin);
	const fautes = [];
	for (const m of source.matchAll(NOM_DU_PROFIL)) {
		if (dans(muettes, m.index)) continue;
		const capture =
			AVANT_CAPTURE.test(source.slice(Math.max(0, m.index - 30), m.index)) &&
			APRES_CAPTURE.test(source.slice(m.index + m[0].length));
		if (!capture) fautes.push(ligneDe(source, m.index));
	}
	return fautes;
}

/** L'heure du poste : `Date.now()`, `new Date()` sans argument. */
const HEURE_DU_POSTE = /\bDate\.now\s*\(\s*\)|\bnew\s+Date\b(?!\s*\(\s*[^\s)])/g;

/**
 * Les formes où l'heure RÉELLE du poste est la bonne, déclarées : fichier → forme
 * exacte (sur une ligne) → raison. Chacune doit encore servir.
 */
const HEURE_REELLE = {
	'e2e/bascule-theme.spec.ts': {
		//  Mesuré le 14/12/2026 : avec `maintenant()`, la tranche « deux ans plus tard »
		//  lisait −365 jours au lieu de +365.
		'cookie!.expires * 1000 - Date.now()':
			'le navigateur date le `Max-Age` du cookie à son horloge réelle, que `page.clock` n’avance pas',
	},
};

const heuresServies = new Set();

/** Les lignes d'un spec qui lisent l'heure du poste côté Node. PURE, hors `heuresServies`. */
export function heuresDuPoste(source, chemin = '', declarations = HEURE_REELLE) {
	const { muettes, navigateur } = plagesSures(source, chemin);
	const declarees = Object.keys(declarations[chemin] ?? {});
	const lignes = source.split('\n');
	const fautes = [];
	for (const m of source.matchAll(HEURE_DU_POSTE)) {
		if (dans(muettes, m.index) || dans(navigateur, m.index)) continue;
		const n = ligneDe(source, m.index);
		const forme = declarees.find((f) => lignes[n - 1].includes(f));
		if (forme) heuresServies.add(`${chemin} → ${forme}`);
		else fautes.push(n);
	}
	return fautes;
}

/** Les formes de `HEURE_REELLE` qu'aucun spec ne porte plus. */
const heuresMortes = () =>
	Object.entries(HEURE_REELLE).flatMap(([chemin, formes]) =>
		Object.keys(formes)
			.map((f) => `${chemin} → ${f}`)
			.filter((cle) => !heuresServies.has(cle)),
	);

const etiquettes = controler({
	racine: 'e2e',
	extensions: ['.spec.ts'],
	temoin: null,
	fautes: mesuresNonEtiquetees,
	cas: [
		//  🔴 Le cas fautif : la mesure dans un test sans étiquette.
		[
			"test('la page tient', async ({ page }) => {\n\tawait attendreSansDefilementHorizontal(page);\n});",
			1,
		],
		//  La forme voulue, sur une ligne puis coupée par Prettier.
		[
			"test('la page tient @mise-en-page', async ({ page }) => {\n\tawait attendreSansDefilementHorizontal(page);\n});",
			0,
		],
		[
			"test(\n\t'un long titre @mise-en-page',\n\tasync ({ page }) => {\n\t\tawait attendreSansDefilementHorizontal(page);\n\t},\n);",
			0,
		],
		//  Un titre gabarit, dans une boucle.
		[
			'\ttest(`${chemin} : sans débord @mise-en-page`, async ({ page }) => {\n\t\tawait attendreSansDefilementHorizontal(page);',
			0,
		],
		[
			'\ttest(`${chemin} : sans débord`, async ({ page }) => {\n\t\tawait attendreSansDefilementHorizontal(page);',
			1,
		],
		//  L'étiquette au milieu du titre n'est pas lue comme telle ici.
		[
			"test('@mise-en-page au début', async ({ page }) => {\n\tawait attendreSansDefilementHorizontal(page);",
			1,
		],
		//  Un `describe` étiqueté ne suffit pas : c'est le test qui compte.
		[
			"test.describe('x @mise-en-page', () => {\n\ttest('y', async ({ page }) => {\n\t\tawait attendreSansDefilementHorizontal(page);",
			1,
		],
		//  Une mesure hors de tout test (aide locale) : refusée, elle ne serait jamais étiquetée.
		['async function verifier(page) {\n\tawait attendreSansDefilementHorizontal(page);\n}', 1],
		//  L'import et un commentaire ne mesurent rien.
		["import { attendreSansDefilementHorizontal } from './defilement';", 0],
		["test('x', async () => {\n\t// attendreSansDefilementHorizontal(page) plus tard", 0],
	],
	ok: 'Tests de mise en page : chaque mesure du défilement est étiquetée, donc jouée sous WebKit',
	ko: 'mesure(s) du défilement dans un test sans l’étiquette @mise-en-page',
	conseil:
		'Finir le titre du test par « @mise-en-page » (`e2e/mise-en-page.ts`) : il sera joué aussi sous WebKit (profils webkit-bureau et webkit-mobile).',
});

const profils = controler({
	racine: 'e2e',
	extensions: ['.ts'],
	temoin: null,
	fautes: profilsLusParLeurNom,
	cas: [
		//  🔴 Les formes fautives du 13/12/2026 (#3447).
		["test.skip(info.project.name !== 'bureau', 'la grille vaut pour un ordinateur');", 1],
		["if (info.project.name.includes('mobile')) {\n\treturn;\n}", 1],
		["const telephone = test.info().project.name === 'mobile';", 1],
		['releverEcran(page, e, ecartsDe(ECARTS, e.titre, info.project.name));', 1],
		['const { name } = info.project;', 1],
		["if (info.project['name'] === 'mobile') return;", 1],
		["if (info.project?.name === 'mobile') return;", 1],
		//  Le nom hors du chemin d'une capture n'est plus un nom de capture.
		['const nom = `${info.project.name}`;', 1],
		//  Le seul usage admis : nommer une capture, sur une ligne ou coupée par Prettier.
		[
			'await bloc.screenshot({ path: `test-results/assistant-ia-${test.info().project.name}.png` });',
			0,
		],
		['\tpath: `test-results/registre-${info.project.name}.png`,', 0],
		//  Ce que le profil émule ; un commentaire, une chaîne.
		["test.skip(!info.project.use.isMobile, 'la grille vaut pour un ordinateur');", 0],
		["test.skip(!info.project.use.hasTouch, 'la règle ne vise que `pointer: coarse`');", 0],
		["// jamais info.project.name === 'mobile'", 0],
		["const raison = 'pas info.project.name';", 0],
	],
	ok: 'Profils des tests : lus par ce qu’ils émulent, le nom ne nomme que des captures',
	ko: 'lecture(s) du profil par son nom',
	conseil:
		'Lire `info.project.use.isMobile` (mise en page du téléphone) ou `info.project.use.hasTouch` (pointeur grossier) : sous `webkit-bureau` et `webkit-mobile`, le nom diffère et le test serait sauté ou faussé (#3447).',
});

const heures = controler({
	racine: 'e2e',
	extensions: ['.spec.ts'],
	temoin: null,
	fautes: heuresDuPoste,
	cas: [
		//  🔴 La forme fautive du 13/12/2026 (#3447), et sa pareille sans argument.
		['expect(cookie!.expires * 1000 - Date.now()).toBeGreaterThan(360 * 86400000);', 1],
		['const hier = new Date();', 1],
		['const t = new Date;', 1],
		//  Lue côté Node dans un gabarit : c'est encore l'heure du poste.
		['await page.screenshot({ path: `x-${Date.now()}.png` });', 1],
		//  Après la fermeture d'un `evaluate`, on est revenu côté Node.
		['await page.evaluate(() => 1);\nconst t = Date.now();', 1],
		//  `new Date(x)` : la date vient de `x`.
		['const d = new Date(maintenant() - 3 * 86400000).toISOString();', 0],
		["await page.clock.setFixedTime(new Date('2026-11-09T17:00:00+01:00'));", 0],
		['const d = new Date(\n\tmaintenant(),\n);', 0],
		//  Le code joué dans la page lit l'horloge de la page.
		['const debut = await page.evaluate(() => Date.now());', 0],
		['await carte.evaluate((c) => {\n\tconst t = new Date();\n\treturn t.getDay();\n});', 0],
		["await page.evaluate(() => {\n\tconst s = ')';\n\treturn Date.now();\n});", 0],
		['await page.waitForFunction(() => Date.now() > 0);', 0],
		['await page.addInitScript(() => {\n\twindow.t0 = Date.now();\n});', 0],
		["await page.evaluate(async () => [1, (await import('/src/x.ts')).f(Date.now())]);", 0],
		//  Les arguments qui suivent la fonction sont calculés par Node.
		['await page.evaluate((t) => t > 0, Date.now());', 1],
		//  Ni une expression régulière, ni un `//` dans une chaîne, ni une division ne
		//  désaccordent l'analyse (`images-protegees.spec.ts`, 14/12/2026).
		["const motif = /\\(l'heure/;\nconst t = Date.now();", 1],
		["await page.evaluate(() => /\\)/.test('x') && Date.now() > 0);", 0],
		["const gif = Buffer.from('AAAP///yH5', 'base64');\nconst t = Date.now();", 1],
		['const n = (a / 2) / Date.now();', 1],
		//  Un titre, un commentaire.
		["test('Date.now() ne se lit pas ici', async () => {});", 0],
		['// jamais Date.now() côté Node', 0],
	],
	ok: 'Heure des specs : lue par `maintenant()` côté Node, par la page dans la page',
	ko: 'lecture(s) de l’heure du poste côté Node, dans un spec',
	conseil:
		'Lire `maintenant()` (`e2e/horloge.ts`) : il suit `E2E_AVANCE_JOURS`, que l’heure du poste ignore. Une forme où l’heure RÉELLE est la bonne se déclare dans `HEURE_REELLE`, avec sa raison.',
});

/*  Une déclaration de `HEURE_REELLE` vaut pour SA forme, dans SON fichier : l'autotest le
    rejoue sur une table fictive, avec l'analyse qui ne se referme pas. Hors autotest,
    une forme déclarée qui ne sert plus est une faute. */
const FICHIER = 'e2e/fictif.spec.ts';
const DECLAREE = 'expect(cookie!.expires * 1000 - Date.now()).toBeGreaterThan(1);';
const TABLE = { [FICHIER]: { 'cookie!.expires * 1000 - Date.now()': 'raison' } };
/** L'analyse qui ne se referme pas lève une erreur : jamais un ✓ sur ce qu'on n'a pas lu. */
const leve = (f) => {
	try {
		f();
		return false;
	} catch {
		return true;
	}
};
const declarations = process.argv.includes('--selftest')
	? rejouerAttendus([
			['la forme déclarée, dans son fichier', heuresDuPoste(DECLAREE, FICHIER, TABLE), []],
			['la même forme, ailleurs', heuresDuPoste(DECLAREE, 'e2e/autre.spec.ts', TABLE), [1]],
			[
				'une autre forme, dans le fichier déclaré',
				heuresDuPoste('const t = Date.now();', FICHIER, TABLE),
				[1],
			],
			[
				'une parenthèse jamais refermée : INCONNU (erreur), pas ✓',
				leve(() => heuresDuPoste('await page.evaluate((x) => {\n\treturn x;\n')),
				true,
			],
			[
				'un gabarit jamais refermé : INCONNU pour les profils aussi',
				leve(() => profilsLusParLeurNom('const s = `debut ${info.project.name}')),
				true,
			],
		])
	: Number(heuresMortes().length > 0);
if (declarations && !process.argv.includes('--selftest'))
	console.error(
		`✗ HEURE_REELLE : forme(s) qui ne servent plus — les retirer : ${heuresMortes().join(', ')}`,
	);

process.exit(etiquettes || profils || heures || declarations);

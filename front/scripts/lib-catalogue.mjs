/**
 * **Le catalogue de traduction, jugé sur des chaînes** — les règles de `check-catalogue.mjs`.
 *
 * ## Pourquoi (#3299, chantier bilingue #3291)
 *
 * L'interface a une seconde langue, l'anglais, en catalogue aux clés FRANÇAISES
 * (`standards/11` §8) : la clé de `t('Se connecter')` est le libellé français lui-même,
 * et `src/lib/i18n/en/` en porte la traduction. Rien d'autre ne voit qu'une clé n'a pas
 * de traduction — l'écran anglais afficherait du français sans un mot —, qu'une
 * traduction ne sert plus, qu'une variable `{nom}` s'est perdue en route, ou qu'un terme
 * de copropriété est traduit autrement que par le glossaire unique du serveur.
 *
 * Ce module ne connaît ni le dépôt ni ses fichiers : il reçoit des sources et des
 * tables, il rend des fautes. `check-catalogue.mjs` lit, et porte l'autotest.
 */
import { MOTIF_CLE_PLURIEL, MOTIF_CLE_TRADUCTION, texteVisible } from './lib-vocabulaire.mjs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';

/** Un catalogue de langue traduite : `src/lib/i18n/<langue>/…` (le français n'en a pas). */
export const CATALOGUE_TRADUIT = /^lib\/i18n\/(?!fr\/)[a-z]{2}\//;

/** Le fichier (chemin relatif à `src/`, séparateur `/`) est-il un catalogue traduit ? PURE. */
export function estCatalogueTraduit(rel) {
	return CATALOGUE_TRADUIT.test(rel);
}

/** `\'` → `'` : la clé telle que l'écrit le catalogue, lu sur l'arbre syntaxique. PURE. */
function sansEchappement(texte) {
	return texte.replace(/\\(.)/g, '$1');
}

/** Le numéro de ligne d'une position. PURE. */
function ligneDe(source, index) {
	return source.slice(0, index).split('\n').length;
}

/**
 * Les clés LITTÉRALES d'un fichier, et les appels dont la clé ne l'est pas.
 *
 * @returns `{ cles: [{ cle, ligne }], dynamiques: [{ ligne, extrait }] }`
 */
export function appelsDeTraduction(source) {
	const propre = neutraliserCommentaires(source);
	const cles = [];
	for (const motif of [MOTIF_CLE_TRADUCTION, MOTIF_CLE_PLURIEL])
		for (const m of propre.matchAll(new RegExp(motif.source, 'g')))
			cles.push({ cle: sansEchappement(m[1] ?? m[2]), ligne: ligneDe(propre, m.index) });
	cles.sort((a, b) => a.ligne - b.ligne);
	const dynamiques = [];
	for (const m of propre.matchAll(/(?<![\w$.])\$?tn?\(\s*(?!['"\s])([^)\n]{0,60})/g))
		dynamiques.push({ ligne: ligneDe(propre, m.index), extrait: m[0] });
	return { cles, dynamiques };
}

/** Les variables `{nom}` d'un texte, triées et sans doublon. PURE. */
export function variablesDe(texte) {
	return [...new Set([...texte.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))].sort();
}

/** Minuscules, apostrophe droite, espaces simples : la forme sous laquelle on compare. PURE. */
function normal(texte) {
	return texte.normalize('NFC').replace(/[’ʼ]/g, "'").replace(/\s+/g, ' ').toLowerCase();
}

/**
 * Les termes du glossaire qu'une clé française emploie — les plus longs d'abord, et un
 * terme trouvé retire son passage : « règlement de copropriété » n'exige pas aussi
 * « copropriété ». Un sigle (AG, CS, PV) se lit à la casse près. PURE.
 */
export function termesEmployes(cle, glossaire) {
	const termes = Object.entries(glossaire).sort(([, a], [, b]) => b.fr.length - a.fr.length);
	let reste = cle.normalize('NFC').replace(/[’ʼ]/g, "'");
	const trouves = [];
	for (const [code, terme] of termes) {
		const { fr: francais } = terme;
		const sigle = francais === francais.toUpperCase();
		//  Le pluriel français (« lots », « bâtiments », « bureaux ») est le même terme — y
		//  compris d'un terme composé, chaque mot accordé (« copropriétaires occupants »).
		const corps = francais
			.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
			.replace(/'/g, "['’]")
			.replace(/ /g, '[sx]? ');
		const motif = new RegExp(
			`(?<![\\p{L}\\p{N}])${corps}[sx]?(?![\\p{L}\\p{N}])`,
			sigle ? 'u' : 'iu',
		);
		const m = motif.exec(reste);
		if (!m) continue;
		trouves.push({ code, ...terme });
		reste = reste.slice(0, m.index) + ' '.repeat(m[0].length) + reste.slice(m.index + m[0].length);
	}
	return trouves;
}

/**
 * Les fautes du catalogue.
 *
 * - `utilisees` : `[{ fichier, ligne, cle }]` — les clés littérales du code ;
 * - `dynamiques` : `[{ fichier, ligne, extrait }]` — les appels à clé non littérale ;
 * - `declarees` : `[{ fichier, cles, raison }]` — les appels dynamiques admis, et les
 *   clés qu'ils peuvent recevoir (lues dans leur source, jamais recopiées) ;
 * - `domaines` : `{ <domaine>: { <clé>: <traduction> } }` — les fichiers du catalogue ;
 * - `fusion` : le catalogue publié (`CATALOGUE_EN`), qui doit être leur réunion ;
 * - `glossaire` : `{ <code>: { fr, en } }` ;
 * - `identiques` : `{ <clé>: <raison> }` — une traduction égale à sa clé, voulue.
 *
 * @returns `[string]`, vide si tout est conforme. PURE.
 */
export function fautesDuCatalogue({
	utilisees,
	dynamiques,
	declarees,
	domaines,
	fusion,
	glossaire,
	identiques,
}) {
	const fautes = [];
	const vues = new Map();
	for (const [domaine, table] of Object.entries(domaines))
		for (const cle of Object.keys(table)) {
			if (vues.has(cle))
				fautes.push(`« ${cle} » traduite deux fois (${vues.get(cle)} et ${domaine})`);
			vues.set(cle, domaine);
		}
	const reunion = Object.assign({}, ...Object.values(domaines));
	const horsFusion = Object.keys(reunion).filter((c) => fusion[c] !== reunion[c]);
	const horsDomaine = Object.keys(fusion).filter((c) => !(c in reunion));
	for (const c of [...horsFusion, ...horsDomaine])
		fautes.push(`« ${c} » : le catalogue publié n'est pas la réunion de ses domaines`);

	const admisDynamiques = new Set(declarees.map((d) => d.fichier));
	for (const d of dynamiques)
		if (!admisDynamiques.has(d.fichier))
			fautes.push(
				`${d.fichier}:${d.ligne} : clé non littérale (${d.extrait.trim()}) — ` +
					'aucun contrôle ne peut dire si elle est traduite',
			);
	for (const d of declarees)
		if (!dynamiques.some((x) => x.fichier === d.fichier))
			fautes.push(`${d.fichier} : appel dynamique déclaré, mais il n'y en a plus`);

	const demandees = new Map();
	for (const u of utilisees)
		if (!demandees.has(u.cle)) demandees.set(u.cle, `${u.fichier}:${u.ligne}`);
	for (const d of declarees)
		for (const cle of d.cles)
			if (!demandees.has(cle)) demandees.set(cle, `${d.fichier} (dynamique)`);

	for (const [cle, ou] of demandees)
		if (!(cle in reunion)) fautes.push(`${ou} : « ${cle} » n'a pas de traduction anglaise`);
	for (const cle of Object.keys(reunion))
		if (!demandees.has(cle))
			fautes.push(`« ${cle} » (${vues.get(cle)}) : traduite, mais employée nulle part`);

	for (const [cle, en] of Object.entries(reunion)) {
		if (typeof en !== 'string' || !en.trim()) {
			fautes.push(`« ${cle} » : traduction vide`);
			continue;
		}
		if (variablesDe(cle).join() !== variablesDe(en).join())
			fautes.push(`« ${cle} » → « ${en} » : les variables {…} diffèrent`);
		if (en === cle && !(cle in identiques))
			fautes.push(`« ${cle} » : la traduction recopie la clé — la déclarer dans IDENTIQUES`);
		for (const { fr: francais, en: anglais, code } of termesEmployes(cle, glossaire))
			if (!normal(en).includes(normal(anglais)))
				fautes.push(
					`« ${cle} » → « ${en} » : « ${francais} » se traduit « ${anglais} » (glossaire, ${code})`,
				);
	}
	for (const cle of Object.keys(identiques))
		if (reunion[cle] !== cle) fautes.push(`IDENTIQUES : « ${cle} » ne sert plus`);
	return fautes;
}

/** Les expressions `{…}` du balisage blanchies, sur plusieurs lignes s'il le faut et
 *  imbrications comprises ; les fins de ligne restent (les numéros de ligne aussi). PURE. */
function sansExpressions(texte) {
	let sortie = '';
	let profondeur = 0;
	for (const c of texte) {
		if (c === '{') profondeur += 1;
		const dedans = profondeur > 0;
		if (c === '}') profondeur = Math.max(0, profondeur - 1);
		sortie += dedans && c !== '\n' ? ' ' : c;
	}
	return sortie;
}

/**
 * Un élément `lang="fr"` blanchi jusqu'à sa balise fermante : un texte DÉCLARÉ français,
 * qui ne se traduit pas — un texte juridique, qui fait foi en français jusqu'à sa
 * traduction relue (#3291, décision 3). Les fins de ligne restent. PURE.
 */
export function sansFrancaisDeclare(source) {
	const blanc = (m) => m.replace(/[^\n]/g, ' ');
	let sortie = source;
	const ouvrante = /<([a-zA-Z][\w-]*)\b[^>]*\blang="fr"[^>]*>/g;
	let m;
	while ((m = ouvrante.exec(sortie))) {
		const nom = m[1];
		const jetons = new RegExp(`<${nom}\\b[^>]*?(/?)>|</${nom}\\s*>`, 'g');
		jetons.lastIndex = m.index + m[0].length;
		let profondeur = 1;
		let fin = sortie.length;
		let j;
		while (profondeur && (j = jetons.exec(sortie))) {
			if (j[0].startsWith('</')) profondeur -= 1;
			else if (!j[1]) profondeur += 1;
			if (!profondeur) fin = j.index + j[0].length;
		}
		sortie = sortie.slice(0, m.index) + blanc(sortie.slice(m.index, fin)) + sortie.slice(fin);
		ouvrante.lastIndex = m.index + 1;
	}
	return sortie;
}

/** Les attributs qui se LISENT : un texte écrit en dur y échappe à la traduction. */
const ATTRIBUTS_LUS =
	/\b(aria-label|title|placeholder|alt|libelle|titre|sousTitre|label|descriptif|messageChargement)="([^"{]*\p{L}[^"{]*)"/gu;

/**
 * Le texte écrit EN DUR dans un fichier d'une zone traduite : du texte de balisage qui
 * porte une lettre, ou un attribut lu à valeur littérale. Tout ce qui se lit y passe
 * par `$t(…)`, hors d'un élément déclaré `lang="fr"` (`sansFrancaisDeclare`). Les chaînes du `<script>` ne sont pas lues : la relecture les porte.
 *
 * @returns `[{ ligne, texte }]` PURE.
 */
export function texteEnDur(brut) {
	const source = sansFrancaisDeclare(brut);
	const fautes = [];
	sansExpressions(texteVisible(source))
		//  Une entité (`&nbsp;`, `&#x1F4CB;`) n'est pas un mot : ses lettres ne se lisent pas.
		.replace(/&(?:#x?[0-9a-f]+|[a-z]+);/gi, ' ')
		.split('\n')
		.forEach((ligne, i) => {
			const texte = ligne.trim();
			if (/\p{L}/u.test(texte)) fautes.push({ ligne: i + 1, texte: texte.slice(0, 80) });
		});
	const balisage = source
		//  La fin de balise admet des espaces et des attributs (`</script >`) : même motif que
		//  `check-imports-rattrapes` et `check-vocabulaire-recopie` (CodeQL js/bad-tag-filter).
		.replace(/<script\b[^>]*>[\s\S]*?<\/script\b[^>]*>/gi, (m) => m.replace(/[^\n]/g, ' '))
		.replace(/<!--[\s\S]*?-->/g, (m) => m.replace(/[^\n]/g, ' '));
	for (const m of balisage.matchAll(ATTRIBUTS_LUS))
		fautes.push({ ligne: ligneDe(balisage, m.index), texte: `${m[1]}="${m[2]}"` });
	return fautes.sort((a, b) => a.ligne - b.ligne);
}

/**
 * Les modules qu'une source importe — `from '…'` et `import('…')` —, tels qu'écrits. PURE.
 */
export function modulesImportes(source) {
	return [
		...neutraliserCommentaires(source).matchAll(
			/\bfrom\s+['"]([^'"]+)['"]|\bimport\(\s*['"]([^'"]+)['"]\s*\)/g,
		),
	].map((m) => m[1] ?? m[2]);
}

/**
 * Les fichiers ATTEINTS depuis des racines en suivant les imports : une page, et chaque
 * composant ou module qu'elle rend, de proche en proche (#3300). Une zone traduite se
 * déclare par ses ROUTES ; ce qu'elles affichent en hérite, sans liste à tenir — un
 * composant neuf posé dans un écran traduit l'est d'office.
 *
 * @param racines `[chemin]` ; @param dependances `(chemin) => [chemin]` (résolus).
 * @returns `Set<chemin>`, racines comprises. PURE.
 */
export function fichiersAtteints(racines, dependances) {
	const vus = new Set();
	const pile = [...racines];
	while (pile.length) {
		const f = pile.pop();
		if (vus.has(f)) continue;
		vus.add(f);
		pile.push(...dependances(f));
	}
	return vus;
}

/**
 * Un toast dont le message est écrit en dur — `toast('error', 'Échec')`, un gabarit
 * `` `…` `` compris : il échappe à `texteEnDur`, qui ne lit pas le `<script>`, et c'est
 * la phrase qu'un écran affiche le plus souvent (#3300). `toast('error', messageErreur(e))`
 * et `toast('success', $t('…'))` passent.
 *
 * @returns `[{ ligne, texte }]` PURE.
 */
export function toastsEnDur(source) {
	const propre = neutraliserCommentaires(source);
	const fautes = [];
	const motif = /\btoast\(\s*['"]\w+['"]\s*,\s*(['"`])((?:\\.|(?!\1)[^\\])*)\1/g;
	for (const m of propre.matchAll(motif))
		if (/\p{L}/u.test(m[2].replace(/\$\{[^}]*\}/g, '')))
			fautes.push({ ligne: ligneDe(propre, m.index), texte: m[2].slice(0, 80) });
	return fautes;
}

/**
 * Les codes de refus qu'un écran reconnaît (`#lib/api/refus`) et que l'API ne sert pas :
 * le serveur renomme un code, l'écran ne le reconnaîtrait plus, sans un mot (#3300).
 *
 * @param reconnus `{ nom: code }` ; @param servis le catalogue des messages de l'API.
 * @returns `[string]` PURE.
 */
export function codesDeRefusInconnus(reconnus, servis) {
	return Object.entries(reconnus)
		.filter(([, code]) => !(code in servis))
		.map(([nom, code]) => `#lib/api/refus : « ${nom} » vaut « ${code} », que l'API ne sert pas`);
}

/**
 * Le rendu serveur ne doit pas devenir asynchrone : la langue de la page vit dans l'état
 * du module `#lib/i18n`, posé par le layout racine au début d'un rendu SYNCHRONE — deux
 * requêtes ne s'y entrelacent pas. Un rendu asynchrone (`experimental.async` du
 * compilateur Svelte) les entrelacerait : une page partirait dans la langue d'une autre.
 *
 * @returns `true` si la configuration l'active. PURE.
 */
export function renduAsynchrone(configVite) {
	return /\basync\s*:\s*true\b/.test(neutraliserCommentaires(configVite));
}

/** Les cas de l'autotest ; `verifier(titre, obtenu, attendu)` porte le journal. */
export function casCatalogue(verifier) {
	const glossaire = {
		lot: { fr: 'lot', en: 'unit' },
		copropriete: { fr: 'copropriété', en: 'co-owned building' },
		reglement: { fr: 'règlement de copropriété', en: 'co-ownership rules' },
		cs: { fr: 'CS', en: 'council' },
		coproprietaire_occupant: { fr: 'copropriétaire occupant', en: 'owner-occupier' },
	};
	const base = (sur = {}) => ({
		utilisees: [{ fichier: 'a.svelte', ligne: 1, cle: 'Mes lots' }],
		dynamiques: [],
		declarees: [],
		domaines: { habillage: { 'Mes lots': 'My units' } },
		fusion: { 'Mes lots': 'My units' },
		glossaire,
		identiques: {},
		...sur,
	});
	const n = (sur) => fautesDuCatalogue(base(sur)).length;
	verifier('le catalogue conforme passe', n(), 0);
	verifier(
		'une clé sans traduction est refusée',
		n({ utilisees: [{ fichier: 'a.svelte', ligne: 1, cle: 'Se connecter' }, ...base().utilisees] }),
		1,
	);
	verifier('une traduction que personne n’emploie est refusée', n({ utilisees: [] }), 1);
	verifier(
		'une variable perdue est refusée',
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle: 'Bonjour {prenom}' }],
			domaines: { a: { 'Bonjour {prenom}': 'Hello' } },
			fusion: { 'Bonjour {prenom}': 'Hello' },
		}),
		1,
	);
	verifier(
		'un terme du glossaire traduit autrement est refusé',
		n({ domaines: { habillage: { 'Mes lots': 'My lots' } }, fusion: { 'Mes lots': 'My lots' } }),
		1,
	);
	verifier(
		'le terme le plus long retire le plus court',
		termesEmployes('Le règlement de copropriété', glossaire).map((t) => t.code),
		['reglement'],
	);
	verifier(
		'le pluriel d’un terme composé est le même terme',
		termesEmployes('Copropriétaires occupants', glossaire).map((t) => t.code),
		['coproprietaire_occupant'],
	);
	verifier('un sigle se lit à la casse près', termesEmployes('le cs du mois', glossaire).length, 0);
	verifier(
		'une clé traduite dans deux domaines est refusée',
		n({ domaines: { a: { 'Mes lots': 'My units' }, b: { 'Mes lots': 'My units' } } }),
		1,
	);
	verifier('un domaine absent du catalogue publié est refusé', n({ fusion: {} }), 1);
	verifier(
		'un appel à clé non littérale est refusé',
		n({ dynamiques: [{ fichier: 'b.svelte', ligne: 3, extrait: 't(x)' }] }),
		1,
	);
	verifier(
		'un appel dynamique déclaré exige la traduction de ses clés',
		n({
			dynamiques: [{ fichier: 'b.svelte', ligne: 3, extrait: 't(x)' }],
			declarees: [{ fichier: 'b.svelte', cles: ['Accueil'], raison: 'test' }],
		}),
		1,
	);
	verifier(
		'une déclaration dynamique morte est refusée',
		n({ declarees: [{ fichier: 'b.svelte', cles: [], raison: 'test' }] }),
		1,
	);
	verifier(
		'une traduction qui recopie sa clé est refusée',
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle: 'FAQ' }],
			domaines: { a: { FAQ: 'FAQ' } },
			fusion: { FAQ: 'FAQ' },
		}),
		1,
	);
	verifier(
		'… sauf déclarée',
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle: 'FAQ' }],
			domaines: { a: { FAQ: 'FAQ' } },
			fusion: { FAQ: 'FAQ' },
			identiques: { FAQ: 'sigle commun' },
		}),
		0,
	);
	verifier('une déclaration IDENTIQUES morte est refusée', n({ identiques: { FAQ: 'x' } }), 1);
	verifier(
		'les clés d’un fichier, aux deux guillemets, et la clé dynamique',
		appelsDeTraduction(`{$t('Se connecter')}\n{$t("L'adresse")}\n{$t(item.label)}`),
		{
			cles: [
				{ cle: 'Se connecter', ligne: 1 },
				{ cle: "L'adresse", ligne: 2 },
			],
			dynamiques: [{ ligne: 3, extrait: '$t(item.label' }],
		},
	);
	verifier('un commentaire ne compte pas', appelsDeTraduction("// t('Vieux')").cles, []);
	verifier(
		'texte en dur d’une zone traduite',
		texteEnDur("<p>Connexion</p>\n<p>{$t('Connexion')}</p>\n<span>·</span>").map((f) => f.ligne),
		[1],
	);
	verifier(
		'attribut lu en dur',
		texteEnDur('<a aria-label="Fermer" title={$t(\'Ouvrir\')}>{nom}</a>').length,
		1,
	);
	verifier(
		'une expression sur plusieurs lignes n’est pas du texte',
		texteEnDur('<p>\n{mention(\n\ta,\n\tb,\n)}\n</p>').length,
		0,
	);
	verifier(
		'un texte déclaré français (`lang="fr"`) n’est pas relevé, et lui seul',
		texteEnDur(
			'<div lang="fr">\n<p>Finalité <a href="/x">politique</a></p>\n</div>\n<p>Autre</p>',
		).map((f) => f.ligne),
		[4],
	);
	verifier(
		'une entité n’est pas du texte',
		texteEnDur('<p>{a}&nbsp;&#x1F4CB;&amp;</p>\n<p>Mot&nbsp;</p>').map((f) => f.ligne),
		[2],
	);
	verifier('un attribut traduit passe', texteEnDur("<a title={$t('Ouvrir')}>{nom}</a>").length, 0);
	verifier(
		'un code de refus que l’API ne sert pas est refusé, et lui seul',
		codesDeRefusInconnus({ a: 'connu', b: 'renomme' }, { connu: {} }).length,
		1,
	);
	verifier(
		'la seconde clé d’un accord en nombre est lue',
		appelsDeTraduction("{$tn('{n} affaire', '{n} affaires', n)}").cles.map((c) => c.cle),
		['{n} affaire', '{n} affaires'],
	);
	verifier(
		'… et un accord à clé non littérale est refusé',
		appelsDeTraduction('{$tn(sing, plur, n)}').dynamiques.length,
		1,
	);
	verifier(
		'les modules importés, statiques et différés',
		modulesImportes(
			"import A from '#lib/components/A.svelte';\n// import X from 'x';\nconst B = () => import('./B.svelte');",
		),
		['#lib/components/A.svelte', './B.svelte'],
	);
	verifier(
		'les fichiers atteints de proche en proche, sans boucler',
		[...fichiersAtteints(['p'], (f) => ({ p: ['a'], a: ['b', 'p'], b: [] })[f] ?? [])].sort(),
		['a', 'b', 'p'],
	);
	verifier(
		'un toast écrit en dur est relevé, gabarit compris',
		toastsEnDur(
			"toast('error', 'Échec');\ntoast('success', `${n} envoyés`);\ntoast('error', messageErreur(e));\ntoast('success', $t('Envoyé'));\ntoast('info', `${nom}`);",
		).map((f) => f.ligne),
		[1, 2],
	);

	verifier(
		'un script fermé par `</script >` est masqué en entier',
		texteEnDur('<script>\nconst gabarit = \'<a title="Fermer">\';\n</script >\n<p>{x}</p>').length,
		0,
	);
	verifier('un catalogue traduit se reconnaît', estCatalogueTraduit('lib/i18n/en/auth.ts'), true);
	verifier('le module de langue n’en est pas un', estCatalogueTraduit('lib/i18n/index.ts'), false);
	verifier(
		'le rendu asynchrone est refusé',
		renduAsynchrone('experimental: { async: true }'),
		true,
	);
	verifier('… et son absence passe', renduAsynchrone('compilerOptions: {}'), false);
}

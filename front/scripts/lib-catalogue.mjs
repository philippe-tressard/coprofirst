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
import { sansContexte } from '../src/lib/i18n/contexte.ts';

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

/**
 * Un FRAGMENT de phrase (#3333) : une clé qui commence ou finit par une espace, ou finit par
 * une apostrophe (« Saisissez l’ », « et l' », « : il faut recevoir… »). Écrite autour d'un
 * `<strong>`, elle interdit à l'anglais de réordonner ses mots — une clé par phrase, le mot
 * en valeur par `PhraseBalisee` (`#lib/i18n/phrase`). PURE.
 */
export function estFragment(cle) {
	return /^\s|\s$|['’]$/.test(sansContexte(cle));
}

/** Les variables `{nom}` d'un texte, triées et sans doublon. PURE. */
export function variablesDe(texte) {
	return [...new Set([...texte.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))].sort();
}

/** Minuscules, apostrophe droite, espaces simples : la forme sous laquelle on compare. PURE. */
function normal(texte) {
	return texte.normalize('NFC').replace(/[’ʼ]/g, "'").replace(/\s+/g, ' ').toLowerCase();
}

/** Les formes anglaises qu'un terme admet : sa traduction, et sa forme courte (#3344). PURE. */
export function formesAdmises(terme) {
	return [terme.en, ...(terme.court ? [terme.court] : [])];
}

/**
 * Les termes du glossaire qu'une clé française emploie — les plus longs d'abord, et un
 * terme trouvé retire son passage : « règlement de copropriété » n'exige pas aussi
 * « copropriété ». Un sigle (AG, CS, PV) se lit à la casse près. Un même mot français qui
 * porte deux notions (« mandataire », « compte rendu », #3344) admet les formes de
 * chacune : `{ code, fr, admises }`, `code` joignant les siennes par `|`. Une variable
 * `{nom}` n'est pas un mot : « {objet} créée » ne dit pas « objet » (#3368). PURE.
 */
export function termesEmployes(cle, glossaire) {
	const groupes = new Map();
	for (const [code, terme] of Object.entries(glossaire)) {
		const { fr } = terme;
		const g = groupes.get(fr) ?? { codes: [], fr, admises: [] };
		g.codes.push(code);
		g.admises.push(...formesAdmises(terme));
		groupes.set(fr, g);
	}
	const termes = [...groupes.values()].sort((a, b) => b.fr.length - a.fr.length);
	let reste = cle
		.normalize('NFC')
		.replace(/[’ʼ]/g, "'")
		.replace(/\{\w+\}/g, ' ');
	const trouves = [];
	for (const { codes, fr: francais, admises } of termes) {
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
		trouves.push({ code: codes.join('|'), fr: francais, admises });
		reste = reste.slice(0, m.index) + ' '.repeat(m[0].length) + reste.slice(m.index + m[0].length);
	}
	return trouves;
}

/**
 * Un texte anglais emploie-t-il une forme admise ? Chaque mot au singulier ou au pluriel :
 * « calls for funds » dit « call for funds » (#3376), « co-owned buildings » dit « co-owned
 * building ». Une sous-chaîne, comme avant #3376 : « subtitle » dit « title ». Le juge positif du catalogue et du manuel anglais ; son pendant
 * Python est `api/tests/aides_glossaire.forme_employee`. PURE.
 */
export function formeEmployee(texte, forme) {
	const corps = normal(forme)
		.split(' ')
		.map((mot) => {
			const base = /[^s]s$/.test(mot) ? mot.slice(0, -1) : mot;
			return `${base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?:s|es)?`;
		})
		.join('\\s+');
	return new RegExp(corps, 'iu').test(normal(texte));
}

/** Une forme anglaise, mots entiers, au pluriel ; un sigle (GM) à la casse près. PURE. */
function motifAnglais(forme) {
	const sigle = forme === forme.toUpperCase();
	const corps = (sigle ? forme : normal(forme))
		.split(' ')
		.map((mot) => mot.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
		.join('\\s+');
	return new RegExp(
		`(?<![\\p{L}\\p{N}-])${corps}(?:s|es)?(?![\\p{L}\\p{N}-])`,
		sigle ? 'gu' : 'giu',
	);
}

/**
 * Les traductions RETIRÉES du glossaire (`retirees`, #3344) qu'un texte anglais emploie
 * encore — même quand la clé française ne dit pas le terme (« conseil » seul, « Diagnostic »
 * au singulier). Une forme admise qui CONTIENT la forme retirée (« co-owners' council » pour
 * « council », « access fob » pour « fob ») est masquée d'abord. PURE.
 */
const RETIREES = new WeakMap();

/** Chaque forme retirée, son motif et ceux des formes admises qui la contiennent —
 *  calculés une fois par glossaire, non par traduction. */
function retireesDe(glossaire) {
	if (!RETIREES.has(glossaire)) {
		const termes = Object.values(glossaire);
		const admises = [...new Set(termes.flatMap(formesAdmises))].sort((a, b) => b.length - a.length);
		RETIREES.set(
			glossaire,
			termes.flatMap((terme) =>
				(terme.retirees ?? []).map((forme) => ({
					forme,
					sigle: forme === forme.toUpperCase(),
					motif: motifAnglais(forme),
					masques: admises
						.filter((a) => normal(a) !== normal(forme) && motifAnglais(forme).test(normal(a)))
						.map(motifAnglais),
				})),
			),
		);
	}
	return RETIREES.get(glossaire);
}

export function formesRetirees(en, glossaire) {
	const trouvees = new Set();
	for (const { forme, sigle, motif, masques } of retireesDe(glossaire)) {
		let texte = sigle ? en.replace(/[’ʼ]/g, "'") : normal(en);
		for (const masque of masques) texte = texte.replace(masque, ' ');
		motif.lastIndex = 0;
		if (motif.test(texte)) trouvees.add(forme);
	}
	return [...trouvees].sort();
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
 * - `glossaire` : `{ <code>: { fr, en, court?, retirees? } }` ;
 * - `identiques` : `{ <clé>: <raison> }` — une traduction égale à sa clé, voulue ;
 * - `horsNotion` : `{ <clé>: <raison> }` — une clé où un mot du glossaire ne désigne pas
 *   sa notion (« sans pouvoir valider » : le verbe, pas un pouvoir d'AG) ;
 * - `retireesHorsNotion` : `{ <clé>: <raison> }` — une traduction où une forme retirée
 *   désigne une autre notion (« council road » : une voie communale).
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
	horsNotion = {},
	retireesHorsNotion = {},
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
		if (estFragment(cle))
			fautes.push(`« ${cle} » : fragment de phrase — une clé par phrase, par PhraseBalisee`);
		if (en === cle && !(cle in identiques))
			fautes.push(`« ${cle} » : la traduction recopie la clé — la déclarer dans IDENTIQUES`);
		if (!(cle in horsNotion))
			for (const { fr: francais, admises, code } of termesEmployes(sansContexte(cle), glossaire))
				if (!admises.some((a) => formeEmployee(en, a)))
					fautes.push(
						`« ${cle} » → « ${en} » : « ${francais} » se traduit « ${admises.join(' » ou « ')} » (glossaire, ${code})`,
					);
		if (!(cle in retireesHorsNotion))
			for (const forme of formesRetirees(en, glossaire))
				fautes.push(`« ${cle} » → « ${en} » : « ${forme} » est une traduction retirée (glossaire)`);
	}
	for (const cle of Object.keys(identiques))
		if (reunion[cle] !== cle) fautes.push(`IDENTIQUES : « ${cle} » ne sert plus`);
	for (const [nom, table] of [
		['GLOSSAIRE_HORS_NOTION', horsNotion],
		['RETIREES_HORS_NOTION', retireesHorsNotion],
	])
		for (const cle of Object.keys(table))
			if (!(cle in reunion)) fautes.push(`${nom} : « ${cle} » ne sert plus`);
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

/** Les attributs qui se LISENT : un texte écrit en dur y échappe à la traduction.
 *  `tous` : l'entrée « Tous » de `ChoixPastilles` (#3301). */
const ATTRIBUTS_LUS =
	/\b(aria-label|title|placeholder|alt|libelle|titre|sousTitre|label|descriptif|messageChargement|tous)="([^"{]*\p{L}[^"{]*)"/gu;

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
 * Le libellé par DÉFAUT d'une prop écrit en français (#3415) : `export let libelle =
 * 'Enregistrer'` se rend tel quel, et `texteEnDur` ne lit pas le `<script>`. Le pied commun
 * des formulaires montrait ainsi « Annuler » à toute l'interface anglaise. La forme admise :
 * `export let libelle: string | undefined = undefined`, rendue `{libelle ?? $t('…')}`.
 * Un nom de SECTION (`admis`, lu dans `SECTIONS_LIBELLE`) passe : `titreSection` le traduit
 * au rendu. Une valeur en minuscule est un code, pas un libellé.
 *
 * @returns `[{ ligne, texte }]` PURE.
 */
export function libellesParDefaut(source, admis = new Set()) {
	const fautes = [];
	//  Les trois délimiteurs : Prettier écrit `"Aujourd'hui"` pour garder l'apostrophe.
	for (const m of source.matchAll(/export let (\w+)(?:\s*:[^=;\n]+)?\s*=\s*(['"`])(.*?)\2/g))
		if (/^\p{Lu}/u.test(m[3]) && !admis.has(m[3]))
			fautes.push({ ligne: ligneDe(source, m.index), texte: `${m[1]} = ${m[2]}${m[3]}${m[2]}` });
	return fautes;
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

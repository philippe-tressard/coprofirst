/**
 * **Le manuel anglais tient le pas du français** — les règles de `check-manuel-anglais.mjs`.
 *
 * ## Pourquoi (#3339, chantier bilingue #3291)
 *
 * Le manuel a deux versions depuis le 11/12/2026 : `docs/manuel-utilisateur.html`, la
 * source, et `docs/manuel-utilisateur.en.html`, sa traduction. Deux documents qui décrivent
 * la même chose divergent au premier écran qui change — ce dépôt l'a payé quatre fois
 * (`api/app/utils/manuel_pdf.py`, en tête). La traduction n'est donc pas un second
 * document libre : c'est le français, nœuds de texte traduits en place.
 *
 * ## Les deux invariants
 *
 * 1. **Même squelette.** Retirés les nœuds de texte, les commentaires et les valeurs des
 *    attributs qui se traduisent (`TRADUISIBLES`), les deux documents sont identiques :
 *    mêmes balises dans le même ordre, mêmes ancres, mêmes `data-*` (que les contrôles du
 *    manuel français confrontent au code — ils valent donc pour l'anglais), même feuille de
 *    style, mêmes scripts. Les seules valeurs qui diffèrent sont DÉCLARÉES
 *    (`CORRESPONDANCES`), et une déclaration qui ne sert plus échoue.
 * 2. **Pas de retard.** Chaque bloc du manuel — ce qui suit une balise à `id` ou à
 *    `data-page` — a son empreinte, française et anglaise, rangée dans
 *    `docs/manuel-utilisateur.en.empreintes.json`. Un bloc français changé sans que la
 *    table le sache échoue ; la table ne se réécrit (`--ecrire`) que si le bloc anglais a
 *    changé lui aussi. Une retouche française sans effet sur l'anglais se déclare
 *    (`--sans-traduction <bloc>`), elle ne se glisse pas.
 *
 * Il lit des STRUCTURES et des empreintes, jamais le sens d'une phrase : qu'une traduction
 * soit juste, rien ne le vérifie — elle se relit, écran anglais ouvert.
 *
 * Ce module ne lit aucun fichier : il reçoit des textes, il rend des fautes.
 */
import { createHash } from 'node:crypto';
import { formeEmployee, termesEmployes } from './lib-catalogue.mjs';

/** Les attributs dont la VALEUR se traduit : leur présence compte, pas leur texte. */
export const TRADUISIBLES = new Set(['alt', 'title', 'aria-label']);

/**
 * Les valeurs d'attribut qui DIFFÈRENT entre les deux langues, et pourquoi. Clé :
 * `<attribut>=<valeur française>` ; valeur : la valeur anglaise attendue.
 */
export const CORRESPONDANCES = {
	//  La langue du document, et celle du lien qui mène à l'autre version.
	'lang=fr': 'en',
	'lang=en': 'fr',
	'hreflang=en': 'fr',
	'href=/manuel-utilisateur.en.html': '/manuel-utilisateur.html',
	//  Le PDF composé à partir de CE document : celui de sa langue.
	'href=/api/manuel/pdf?langue=fr': '/api/manuel/pdf?langue=en',
	//  Le badge d'Apple existe dans les deux langues (œuvre d'Apple, `REUSE.toml`).
	'src=/badge-app-store-fr.svg': '/badge-app-store-en.svg',
	//  … qui n'a pas la même largeur : « Download on the » est plus court.
	'width=126': '120',
};

const ATTRIBUT = /([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g;
const JETON =
	/<!--[\s\S]*?-->|<(script|style)\b([^>]*)>([\s\S]*?)<\/\1\s*>|<(\/?)([a-zA-Z][\w-]*)([^>]*)>|<!DOCTYPE[^>]*>|[^<]+/gi;

/**
 * Le document en jetons : `balise` (nom, attributs, fermante), `brut` (le contenu d'un
 * `<style>` ou d'un `<script>`, qui ne se traduit pas), `texte`. Les commentaires sont
 * jetés : ce sont des notes de développement, en français dans les deux. PURE.
 */
export function jetons(html) {
	const sortie = [];
	//  La ligne se compte EN AVANÇANT : la recompter depuis le début à chaque jeton
	//  coûtait 12,5 s des 12,7 s de l'autotest de `lint:manuel-anglais` (#3453).
	let ligne = 1;
	let lu = 0;
	for (const m of html.matchAll(JETON)) {
		for (; lu < m.index; lu++) if (html.charCodeAt(lu) === 10) ligne++;
		const brut = m[0];
		if (brut.startsWith('<!--')) continue;
		if (m[1]) {
			sortie.push({ type: 'balise', nom: m[1].toLowerCase(), attributs: attributs(m[2]), ligne });
			sortie.push({ type: 'brut', texte: m[3], ligne });
			sortie.push({ type: 'balise', nom: `/${m[1].toLowerCase()}`, attributs: [], ligne });
		} else if (m[5]) {
			sortie.push({
				type: 'balise',
				nom: `${m[4]}${m[5].toLowerCase()}`,
				attributs: m[4] ? [] : attributs(m[6]),
				ligne,
			});
		} else if (/^<!DOCTYPE/i.test(brut)) {
			sortie.push({ type: 'balise', nom: '!doctype', attributs: [], ligne });
		} else if (brut.trim()) {
			sortie.push({ type: 'texte', texte: brut, ligne });
		}
	}
	return sortie;
}

function attributs(source) {
	return [...source.replace(/\/\s*$/, '').matchAll(ATTRIBUT)].map((m) => [
		m[1].toLowerCase(),
		m[2] ?? m[3] ?? m[4] ?? null,
	]);
}

/** La forme comparée d'une balise : ses attributs traduisibles réduits à leur nom. PURE. */
function forme(jeton, valeurDe = (nom, v) => v) {
	if (jeton.type === 'brut') return `«brut ${jeton.texte.length} car.»`;
	const attrs = jeton.attributs.map(([nom, v]) =>
		TRADUISIBLES.has(nom) ? `${nom}=…` : v === null ? nom : `${nom}="${valeurDe(nom, v)}"`,
	);
	return `<${[jeton.nom, ...attrs].join(' ')}>`;
}

/**
 * Les écarts de squelette entre le français et l'anglais, au plus `limite`, et les
 * correspondances jamais employées. PURE.
 */
export function ecartsDeSquelette(fr, en, correspondances = CORRESPONDANCES, limite = 8) {
	const employees = new Set();
	const traduite = (nom, v) => {
		const cle = `${nom}=${v}`;
		if (cle in correspondances) {
			employees.add(cle);
			return correspondances[cle];
		}
		return v;
	};
	const a = fr.filter((j) => j.type !== 'texte');
	const b = en.filter((j) => j.type !== 'texte');
	const ecarts = [];
	const n = Math.max(a.length, b.length);
	for (let i = 0; i < n && ecarts.length < limite; i++) {
		const x = a[i];
		const y = b[i];
		if (!x || !y) {
			ecarts.push(
				x
					? `le français continue (ligne ${x.ligne}, ${forme(x)}) là où l'anglais s'arrête`
					: `l'anglais continue (ligne ${y.ligne}, ${forme(y)}) là où le français s'arrête`,
			);
			break;
		}
		const attendu = forme(x, traduite);
		const lu = forme(y);
		const brutDiffere = x.type === 'brut' && (y.type !== 'brut' || x.texte !== y.texte);
		if (attendu !== lu || brutDiffere) {
			ecarts.push(
				`français ligne ${x.ligne}, anglais ligne ${y.ligne} :\n` +
					`      attendu ${brutDiffere ? 'le même contenu de style ou de script' : attendu}\n` +
					`      lu      ${brutDiffere ? 'un contenu différent' : lu}`,
			);
			//  Une balise de plus ou de moins décale tout le reste : le premier écart dit tout.
			if (attendu.split(' ')[0] !== lu.split(' ')[0]) break;
		}
	}
	const inutiles = Object.keys(correspondances).filter((c) => !employees.has(c));
	return { ecarts, inutiles };
}

/** Espaces simples, apostrophes droites : la forme sous laquelle un texte s'empreinte. PURE. */
function normal(texte) {
	return texte
		.normalize('NFC')
		.replace(/&nbsp;|[\u00a0\u202f]/g, ' ')
		.replace(/\s+/g, ' ')
		.trim();
}

/**
 * Les BLOCS du document : un bloc s'ouvre à chaque balise qui porte un `id` ou un
 * `data-page` ; ce qui précède le premier est `_debut`. Son texte réunit ses nœuds de
 * texte et ses attributs traduisibles. Comme les deux squelettes sont identiques, les
 * deux langues ont les mêmes blocs, dans le même ordre. PURE.
 */
export function blocs(liste) {
	const sortie = [{ cle: '_debut', morceaux: [] }];
	for (const j of liste) {
		if (j.type === 'balise') {
			const id = j.attributs.find(([nom]) => nom === 'id')?.[1];
			const page = j.attributs.find(([nom]) => nom === 'data-page')?.[1];
			if (id || page) sortie.push({ cle: id ? `#${id}` : `page:${page}`, morceaux: [] });
			for (const [nom, v] of j.attributs)
				if (TRADUISIBLES.has(nom) && v) sortie.at(-1).morceaux.push(v);
		} else if (j.type === 'texte') sortie.at(-1).morceaux.push(j.texte);
	}
	return sortie.map(({ cle, morceaux }) => ({ cle, texte: normal(morceaux.join(' ')) }));
}

/** L'empreinte d'un texte : seize chiffres hexadécimaux de son SHA-256. PURE. */
export function empreinte(texte) {
	return createHash('sha256').update(texte).digest('hex').slice(0, 16);
}

/** `{ <bloc>: { fr, en } }` — les empreintes actuelles des deux langues. PURE. */
export function empreintesActuelles(blocsFr, blocsEn) {
	const table = {};
	blocsFr.forEach((b, i) => {
		table[b.cle] = { fr: empreinte(b.texte), en: empreinte(blocsEn[i]?.texte ?? '') };
	});
	return table;
}

/**
 * Les blocs en retard : ceux dont l'empreinte rangée n'est plus l'actuelle. `motif` dit
 * lequel des deux textes a bougé. PURE.
 */
export function blocsEnRetard(rangees, actuelles) {
	const retards = [];
	for (const [cle, { fr, en }] of Object.entries(actuelles)) {
		if (!rangees[cle]) {
			retards.push({ cle, motif: 'bloc neuf' });
			continue;
		}
		const { fr: avantFr, en: avantEn } = rangees[cle];
		if (avantFr !== fr && avantEn === en)
			retards.push({ cle, motif: 'français changé, anglais non' });
		else if (avantFr !== fr) retards.push({ cle, motif: 'les deux changés' });
		else if (avantEn !== en) retards.push({ cle, motif: 'anglais changé seul' });
	}
	for (const cle of Object.keys(rangees))
		if (!(cle in actuelles)) retards.push({ cle, motif: 'bloc disparu' });
	return retards;
}

/**
 * La table à écrire, ou les blocs qui l'interdisent : un bloc dont le français a changé
 * sans l'anglais ne se range pas, sauf s'il est déclaré `sansTraduction`. PURE.
 */
export function nouvelleTable(rangees, actuelles, sansTraduction = []) {
	const refus = blocsEnRetard(rangees, actuelles)
		.filter((r) => r.motif === 'français changé, anglais non' && !sansTraduction.includes(r.cle))
		.map((r) => r.cle);
	return { table: actuelles, refus };
}

/**
 * Les blocs restés en français : même texte des deux côtés, alors qu'il y a des mots à
 * traduire. Un bloc de noms propres ou de sigles se déclare dans `identiques`. PURE.
 */
export function blocsNonTraduits(blocsFr, blocsEn, identiques = {}) {
	return blocsFr
		.map((b, i) => ({ cle: b.cle, fr: b.texte, en: blocsEn[i]?.texte }))
		.filter(({ cle, fr, en }) => fr && fr === en && /\p{L}{4,}/u.test(fr) && !(cle in identiques))
		.map(({ cle }) => cle);
}

/** La clé de bloc qu'ouvre une balise, ou `null`. PURE. */
function cleDeBloc(jeton) {
	const id = jeton.attributs.find(([nom]) => nom === 'id')?.[1];
	const page = jeton.attributs.find(([nom]) => nom === 'data-page')?.[1];
	return id ? `#${id}` : page ? `page:${page}` : null;
}

/**
 * Les PHRASES restées en français : un nœud de texte anglais de trois mots ou plus, que
 * le même bloc français porte à l'identique — un bloc à moitié traduit passe le contrôle
 * des blocs, pas celui-ci. Un texte voulu tel quel se déclare dans `identiques`. PURE.
 */
export function textesNonTraduits(fr, en, identiques = {}) {
	const parBloc = (liste) => {
		const table = new Map([['_debut', []]]);
		let cle = '_debut';
		for (const j of liste) {
			if (j.type === 'balise' && cleDeBloc(j)) table.set((cle = cleDeBloc(j)), []);
			else if (j.type === 'texte') table.get(cle).push(j);
		}
		return table;
	};
	const blocsFr = parBloc(fr);
	const fautes = [];
	for (const [cle, textes] of parBloc(en)) {
		const francais = new Set((blocsFr.get(cle) ?? []).map((j) => normal(j.texte)));
		for (const j of textes) {
			const texte = normal(j.texte);
			if (mots(texte) >= 3 && francais.has(texte) && !(texte in identiques))
				fautes.push({ cle, ligne: j.ligne, texte });
		}
	}
	return fautes;
}

/**
 * Les attributs traduisibles restés en français (même valeur des deux côtés). Aucune
 * exemption : la pastille de lecture, qui en avait une, se sert traduite depuis #3349.
 * PURE (squelettes identiques en entrée).
 */
export function attributsNonTraduits(fr, en) {
	const a = fr.filter((j) => j.type === 'balise');
	const b = en.filter((j) => j.type === 'balise');
	const fautes = [];
	a.forEach((x, i) => {
		for (const [nom, v] of x.attributs) {
			if (!TRADUISIBLES.has(nom) || !v || !/\p{L}{4,}/u.test(v)) continue;
			if (b[i]?.attributs.find(([n]) => n === nom)?.[1] === v)
				fautes.push({ ligne: b[i].ligne, nom, valeur: v });
		}
	});
	return fautes;
}

/** Le nombre de mots d'un texte. PURE. */
export function mots(texte) {
	return (texte.match(/[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu) || []).length;
}

/**
 * Les blocs anglais plus longs que `ratio` fois leur français : la traduction n'ajoute
 * rien, le manuel reste court (#3008). L'anglais est d'ordinaire PLUS court. PURE.
 */
export function blocsTropLongs(blocsFr, blocsEn, ratio = 1.3, plancher = 12) {
	return blocsFr
		.map((b, i) => ({ cle: b.cle, fr: mots(b.texte), en: mots(blocsEn[i]?.texte ?? '') }))
		.filter(({ fr, en }) => en > Math.max(plancher, Math.ceil(fr * ratio)));
}

/** Les libellés des maquettes du menu, dans l'ordre (`.maq-item`). PURE. */
export function libellesDesMaquettes(html) {
	return [...html.matchAll(/class="maq-item"><span>([^<]+)<\/span>/g)].map((m) =>
		m[1].replace(/&amp;/g, '&').trim(),
	);
}

/**
 * Les termes du glossaire qu'un bloc français emploie et que son anglais ne traduit pas
 * (règle 6, #3376) — le juge positif de `lint:catalogue` (`termesEmployes`,
 * `formeEmployee`), bloc par bloc. Un emploi hors notion se déclare par bloc
 * (`manuel-hors-notion.mjs`) ; une déclaration qui ne sert plus est refusée. PURE.
 * @returns `{ fautes: [{ cle, fr, admises }], inutiles: ['<bloc> : <terme>'] }`
 */
export function termesNonTraduits(blocsFr, blocsEn, glossaire, horsNotion = {}) {
	const fautes = [];
	const servis = new Set();
	blocsFr.forEach((b, i) => {
		const en = blocsEn[i]?.texte ?? '';
		for (const { fr, admises } of termesEmployes(b.texte, glossaire)) {
			if (admises.some((a) => formeEmployee(en, a))) continue;
			if (horsNotion[b.cle]?.[fr]) servis.add(`${b.cle} : ${fr}`);
			else fautes.push({ cle: b.cle, fr, admises });
		}
	});
	const inutiles = Object.entries(horsNotion)
		.flatMap(([cle, termes]) => Object.keys(termes).map((fr) => `${cle} : ${fr}`))
		.filter((e) => !servis.has(e));
	return { fautes, inutiles };
}

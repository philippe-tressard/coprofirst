/**
 *  **Les séparateurs du texte courant** — « {a} · {b} » (#2362, forme 1).
 *
 *  Entre deux espaces SÉCABLES, le navigateur coupe à la dernière occasion qui
 *  tient — souvent APRÈS le séparateur, qui finit alors sa ligne. La règle du site
 *  (`#lib/separateurs`) : sécable avant, insécable après, écrite par
 *  `{SEPARATEUR.point|tiret|fleche}`.
 *
 *  Ce module ne connaît que le SOURCE d'un composant : il rend la position de
 *  chaque séparateur du texte affiché qui est entouré d'espaces sécables et suivi
 *  d'un mot (du texte, une expression, une balise en ligne, un composant). Il
 *  est lu par `check-espace-blocs.mjs`, qui le refuse, et il a servi une fois à
 *  la conversion des 254 occurrences du dépôt (31/10/2026).
 *
 *  Ce qui n'est pas du texte affiché est blanchi, longueurs gardées : les
 *  commentaires, `<script>` et `<style>`, le contenu de `<option>`, `<textarea>`,
 *  `<pre>`, `<code>` et `<title>` (qui ne passe jamais à la ligne), les attributs
 *  (la balise entière), et les expressions.
 *
 *  Ce qu'il laisse, parce qu'une autre règle de `check-espace-blocs` le tient : le
 *  séparateur en tête de branche (`{#if x} · y`, `{:else} — y`) et en tête
 *  d'élément en ligne (`<span>· y</span>`).
 *
 *  Test : node scripts/check-espace-blocs.mjs --selftest
 */
import { neutraliserCommentaires } from './lib-commentaires.mjs';

/** Les balises qui se lisent DANS une phrase — une après le séparateur est un mot. */
export const EN_LIGNE = 'span|strong|a|em|small|b|i|code|abbr|time|mark|sup|sub';
const EST_EN_LIGNE = new RegExp(`^(?:${EN_LIGNE})$`);

/** Le nom de la constante, par séparateur (`#lib/separateurs`). */
export const NOM_DU_SEPARATEUR = { '·': 'point', '—': 'tiret', '→': 'fleche' };

//  Les marques du texte blanchi : un MOT (la suite d'une phrase), une FRONTIÈRE
//  (un bloc, une balise de bloc : la phrase s'arrête).
const MOT = 'x';
const FRONTIERE = '\ue002';
const OUVRANT = '\ue001'; // `{#if}`, `{:else}`, `{/if}`, `{@…}` (zone privée : jamais dans un source)
//  Une balise en ligne ou un composant : son OUVERTURE n'est pas le mot d'avant, sa
//  FERMETURE n'est pas le mot d'après — Svelte 5 retire l'espace au début et à la fin
//  d'un élément, et prettier-plugin-svelte 4.2 y passe à la ligne (#2900).
const BALISE_OUVRANTE = '\ue003';
const BALISE_FERMANTE = '\ue004';

/** Remplace un fragment par `marque`, sauts de ligne gardés. PURE. */
const masquer = (bloc, marque) => bloc.replace(/[^\n]/g, marque);

/** Les expressions `{…}` de premier niveau, accolades équilibrées : `[début, fin]`. PURE. */
function expressions(texte) {
	const acc = [];
	for (let i = texte.indexOf('{'); i !== -1; i = texte.indexOf('{', i)) {
		let profondeur = 0;
		let j = i;
		for (; j < texte.length; j++) {
			if (texte[j] === '{') profondeur++;
			else if (texte[j] === '}' && --profondeur === 0) break;
		}
		acc.push([i, j + 1]);
		i = j + 1;
	}
	return acc;
}

/** Les expressions `{…}` blanchies. PURE. */
function masquerExpressions(texte) {
	let sortie = texte;
	for (const [i, j] of expressions(texte)) {
		const bloc = texte.slice(i, j);
		sortie =
			sortie.slice(0, i) + masquer(bloc, /^\{[#:/@]/.test(bloc) ? OUVRANT : MOT) + sortie.slice(j);
	}
	return sortie;
}

const SCRIPT_STYLE = /(<(script|style)\b[^>]*>)([\s\S]*?)(<\/\2>)/g;
//  Les éléments dont le texte ne passe jamais à la ligne — et `<code>`, un mot de la phrase.
const HORS_PHRASE = /<(option|textarea|pre|code|title)\b[\s\S]*?<\/\1>/g;
//  Une balise, ouvrante ou fermante, une fois les expressions blanchies.
const BALISE = /<\/?([A-Za-z][\w.:-]*)\b[^>]*>/g;

/** Le balisage seul : commentaires, `<script>` et `<style>` blanchis. PURE. */
const balisage = (source) =>
	neutraliserCommentaires(source).replace(
		SCRIPT_STYLE,
		(_, a, _b, corps, z) => a + masquer(corps, ' ') + z,
	);

/** Le source, où seul le texte affiché reste lisible. PURE. */
export function texteAffiche(source) {
	//  `<code>` se lit dans la phrase : un MOT ; les autres ne passent pas à la ligne.
	const t = masquerExpressions(balisage(source)).replace(HORS_PHRASE, (m, nom) =>
		masquer(m, nom === 'code' ? MOT : FRONTIERE),
	);
	return t.replace(BALISE, (m, nom) => {
		if (!(EST_EN_LIGNE.test(nom) || /^[A-Z]/.test(nom))) return masquer(m, FRONTIERE);
		if (m.startsWith('</')) return masquer(m, BALISE_FERMANTE);
		return masquer(m, m.endsWith('/>') ? MOT : BALISE_OUVRANTE);
	});
}

//  Un mot ou une balise fermée avant (jamais l'ouverture d'une branche ni d'un
//  élément : les règles de tête de branche et de tête d'élément les tiennent), des
//  espaces sécables, le séparateur, des espaces, puis un mot (jamais une fermeture).
const MOTIF = /(?<=[^\s\ue001\ue003])\s+([·—→])\s+(?=[^\s\ue001\ue002\ue004])/g;

/**
 *  Les séparateurs du texte courant : `{ debut, fin, separateur }`, où
 *  `source.slice(debut, fin)` est l'espace, le séparateur et l'espace à remplacer
 *  par `{SEPARATEUR.<nom>}`. PURE.
 */
export function separateursDuTexte(source) {
	return [...texteAffiche(source).matchAll(MOTIF)].map((m) => ({
		debut: m.index,
		fin: m.index + m[0].length,
		separateur: m[1],
	}));
}

//  La clé d'une traduction : ce qui suit `$t(` ou `$tn(` (et `t(`, `tn(` d'une table).
const CLE = /(?:\$|\b)tn?\(\s*$/;

/**
 *  Les chaînes littérales d'un code : `{ debut, fin, cle }` de chaque morceau de
 *  texte — un gabarit en donne un par morceau, ses `${…}` lus comme du code. PURE.
 */
function chaines(code, decalage = 0, acc = []) {
	for (let i = 0; i < code.length; i++) {
		const q = code[i];
		if (q !== "'" && q !== '"' && q !== '`') continue;
		const cle = CLE.test(code.slice(0, i));
		let j = i + 1;
		let debut = j;
		while (j < code.length && code[j] !== q) {
			if (code[j] === '\\') j += 2;
			else if (q === '`' && code.startsWith('${', j)) {
				acc.push({ debut: decalage + debut, fin: decalage + j, cle });
				const [, f] = expressions(code.slice(j + 1))[0] ?? [0, code.length - j - 1];
				chaines(code.slice(j + 2, j + f), decalage + j + 2, acc);
				j += f + 1;
				debut = j;
			} else j++;
		}
		acc.push({ debut: decalage + debut, fin: decalage + j, cle });
		i = j;
	}
	return acc;
}

/** Un séparateur écrit à la main entre deux espaces sécables, dans une chaîne. */
const SEPARATEUR_ECRIT = /[ \t]+([·—→])[ \t]+/g;

/**
 *  Les séparateurs ÉCRITS DANS UNE EXPRESSION du texte affiché (#3521) :
 *  `{nom ? ` · ${nom}` : ''}`, `{liste.join(' · ')}`, `{`${a} — `}`. Une chaîne
 *  n'échappe pas à la règle du texte courant : elle s'affiche, et la ligne se coupe
 *  après le séparateur. Ce qu'il laisse : les attributs (une infobulle, un nom
 *  accessible ne passent pas à la ligne), `<option>`, `<textarea>`, `<pre>`,
 *  `<code>` et `<title>`, les blocs (`{#if}`, `{@html}`), et la CLÉ d'une
 *  traduction, qui se convertit avec son catalogue. Rend `{ debut, fin, separateur,
 *  cle }`, `cle` vrai pour une clé : le contrôle les écarte, le relevé les compte. PURE.
 */
export function separateursDesExpressions(source) {
	const t = balisage(source);
	const masque = masquerExpressions(t);
	const zones = [...masque.matchAll(HORS_PHRASE), ...masque.matchAll(BALISE)].map((m) => [
		m.index,
		m.index + m[0].length,
	]);
	const acc = [];
	for (const [d, f] of expressions(t)) {
		if (/^\{[#:/@]/.test(t.slice(d, d + 2)) || zones.some(([a, b]) => d >= a && d < b)) continue;
		for (const c of chaines(t.slice(d + 1, f - 1), d + 1)) {
			for (const m of t.slice(c.debut, c.fin).matchAll(SEPARATEUR_ECRIT)) {
				const debut = c.debut + m.index;
				acc.push({ debut, fin: debut + m[0].length, separateur: m[1], cle: c.cle });
			}
		}
	}
	return acc;
}

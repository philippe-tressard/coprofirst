/**
 * L'analyse de `check-props-passees.mjs` (#3460) : lire les props déclarées par les
 * composants de `src/lib/components/` et celles que leurs appels passent. Fonctions
 * PURES, éprouvées par `node scripts/check-props-passees.mjs --selftest` ; ce qui est
 * sauté, et pourquoi, est dans l'en-tête du contrôle.
 */
import { posix } from 'node:path';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { balisesOuvrantes, contenuDe, echapperMotif, ligneDe } from './lib-balises.mjs';
import { balisageSeul } from './lib-analyse-styles.mjs';
import { resoudreModule } from './lib-exports-morts.mjs';

export const COMPOSANTS = 'lib/components/';

/** Blanchit un fragment en gardant sa longueur et ses sauts de ligne. */
const blanchir = (bloc) => bloc.replace(/[^\n]/g, ' ');

/** Les props déclarées par `export let`, avec leur ligne. PURE. */
export function propsDeclarees(source) {
	const net = neutraliserCommentaires(source);
	return [...net.matchAll(/^[ \t]*export let ([\w$]+)/gm)].map((m) => ({
		nom: m[1],
		ligne: ligneDe(net, m.index),
	}));
}

/**
 * L'indice qui suit l'accolade fermante de celle ouverte en `debut` (`corps[debut] === '{'`) :
 * les accolades s'équilibrent hors des chaînes et des commentaires. PURE.
 *
 * ⚠️ Un commentaire JS se saute ENTIER (#3510) : l'apostrophe de « avant d'entrer »
 * ouvrait une chaîne jamais refermée, la fin de la balise était avalée, et la prop
 * passée juste après (`onAnnule` d'`InvitePoint`) accusée de mort.
 */
function apresAccolade(corps, debut) {
	let profondeur = 0;
	let guillemet = '';
	let j = debut;
	do {
		const d = corps[j];
		if (guillemet) {
			if (d === guillemet && corps[j - 1] !== '\\') guillemet = '';
		} else if (d === '/' && (corps[j + 1] === '/' || corps[j + 1] === '*')) {
			const fin = corps[j + 1] === '/' ? '\n' : '*/';
			const k = corps.indexOf(fin, j + 2);
			j = k === -1 ? corps.length : k + fin.length;
			continue;
		} else if (d === '"' || d === "'" || d === '`') guillemet = d;
		else if (d === '{') profondeur++;
		else if (d === '}') profondeur--;
		j++;
	} while (j < corps.length && profondeur > 0);
	return j;
}

/**
 * Les noms d'attributs d'une balise ouvrante, et si elle étale un objet. PURE.
 *
 * Suit les guillemets et les accolades : un `>` ou un `=` d'expression ne coupe
 * rien. Les directives `on:`, `let:`, `class:`, `use:`, `transition:`… ne sont
 * pas des props ; `bind:x` en est une.
 */
export function attributsDe(balise) {
	const noms = new Set();
	let etale = false;
	const corps = balise.replace(/^<[\w$.:-]+/, '').replace(/\/?>$/, '');
	let i = 0;
	while (i < corps.length) {
		const c = corps[i];
		if (c === '{') {
			//  Une expression au premier niveau : `{prop}` (raccourci) ou `{...objet}`.
			const j = apresAccolade(corps, i);
			const dedans = corps.slice(i + 1, j - 1).trim();
			if (dedans.startsWith('...')) etale = true;
			else if (/^[\w$]+$/.test(dedans)) noms.add(dedans);
			i = j;
			continue;
		}
		const m = /^[A-Za-z_$][\w$:|.-]*/.exec(corps.slice(i));
		if (!m) {
			i++;
			continue;
		}
		const nom = m[0];
		i += nom.length;
		if (nom.startsWith('bind:')) noms.add(nom.slice(5).split('|')[0]);
		else if (!nom.includes(':')) noms.add(nom);
		//  Saute la valeur : `="…"`, `='…'` (accolades comprises) ou `={…}`.
		while (corps[i] === ' ' || corps[i] === '\t' || corps[i] === '\n') i++;
		if (corps[i] !== '=') continue;
		i++;
		while (corps[i] === ' ' || corps[i] === '\n') i++;
		const q = corps[i];
		if (q === '"' || q === "'") {
			let j = i + 1;
			let profondeur = 0;
			while (j < corps.length && !(corps[j] === q && profondeur === 0)) {
				if (corps[j] === '{') profondeur++;
				else if (corps[j] === '}') profondeur--;
				j++;
			}
			i = j + 1;
		} else if (q === '{') {
			i = apresAccolade(corps, i);
		} else {
			while (i < corps.length && !/\s/.test(corps[i])) i++;
		}
	}
	return { noms, etale };
}

/**
 * Le relevé. `fichiers` : `{ 'chemin relatif à src/': source }`. PURE.
 *
 * Rend `{ composants, appels }` ; chaque composant porte `props`, `passees`,
 * `appels`, `sautes` (les raisons de ne pas le juger).
 */
export function relever(fichiers) {
	const composants = new Map();
	for (const [chemin, source] of Object.entries(fichiers)) {
		if (!chemin.startsWith(COMPOSANTS) || !chemin.endsWith('.svelte')) continue;
		composants.set(chemin, {
			props: propsDeclarees(source),
			passees: new Set(),
			appels: 0,
			sautes: [],
		});
	}
	const nomDe = (chemin) => posix.basename(chemin, '.svelte');
	//  Chemins relatifs à `src/`, le spécificateur portant déjà son `.svelte`.
	const resoudre = (specificateur, depuis) =>
		resoudreModule(depuis, specificateur, (c) => composants.has(c), {
			racine: '',
			suffixes: [''],
		});
	//  Les composants chargés par `import()`, et ceux qu'un snippet relie à une balise.
	const dynamiques = new Map();
	const nets = {};
	for (const [chemin, source] of Object.entries(fichiers)) {
		nets[chemin] = neutraliserCommentaires(source);
		for (const m of nets[chemin].matchAll(/\bimport\(\s*['"]([^'"]+\.svelte)['"]\s*\)/g)) {
			const cible = resoudre(m[1], chemin);
			if (!composants.has(cible)) continue;
			if (!dynamiques.has(cible)) dynamiques.set(cible, new Set());
			dynamiques.get(cible).add(chemin);
		}
	}
	const parNom = new Map([...dynamiques.keys()].map((c) => [nomDe(c), c]));
	const relies = new Set();
	let total = 0;

	for (const chemin of Object.keys(fichiers)) {
		const net = nets[chemin];
		const locaux = new Map();
		for (const m of net.matchAll(
			/\bimport\s+([\w$]+)\s*(?:,\s*\{[^}]*\})?\s*from\s*['"]([^'"]+\.svelte)['"]/g,
		)) {
			const cible = resoudre(m[2], chemin);
			if (composants.has(cible)) locaux.set(m[1], { cible, importe: true });
		}
		if (!chemin.endsWith('.svelte')) {
			for (const { cible } of locaux.values())
				composants.get(cible).sautes.push(`importé par un module : ${chemin}`);
			continue;
		}
		for (const m of net.matchAll(/\{#snippet\s+[\w$]+\(\s*([\w$]+)\s*\)\s*\}/g)) {
			const cible = parNom.get(m[1]);
			if (cible && !locaux.has(m[1])) {
				locaux.set(m[1], { cible, importe: false });
				relies.add(`${cible}|${chemin}`);
			}
		}
		const marque = balisageSeul(net);
		for (const [local, { cible, importe }] of locaux) {
			const fiche = composants.get(cible);
			const balises = balisesOuvrantes(marque, echapperMotif(local));
			for (const b of balises) {
				const { noms, etale } = attributsDe(b.balise);
				if (etale) fiche.sautes.push(`étalé : ${chemin}:${ligneDe(marque, b.index)}`);
				for (const n of noms) fiche.passees.add(n);
				//  Un snippet écrit entre les balises est une prop (Svelte 5) : `contenu`
				//  de `ChargementDiffere`, les créneaux de `ChampsCommuns`.
				for (const s of contenuDe(marque, echapperMotif(local), b).matchAll(
					/\{#snippet\s+([\w$]+)/g,
				))
					fiche.passees.add(s[1]);
				fiche.appels++;
				total++;
			}
			if (!importe) continue;
			//  Employé ailleurs qu'en balise (`this={Nom}`, une valeur passée…) ?
			//  Les chemins `'….svelte'` blanchis : `/A.svelte` y porte le nom en mot entier.
			//  Une annotation de type (`let ref: A | null`, pour un `bind:this`) ne passe rien.
			const sansChemins = net.replace(/(['"])[^'"\n]*\.svelte\1/g, blanchir);
			const mots = [
				...sansChemins.matchAll(
					new RegExp(
						`(?<![\\w$]|\\b(?:let|const)\\s+[\\w$]+\\s*:\\s*)${echapperMotif(local)}(?![\\w$])`,
						'g',
					),
				),
			].length;
			const fermantes = [...marque.matchAll(new RegExp(`</${echapperMotif(local)}(?![\\w$])`, 'g'))]
				.length;
			if (mots - 1 - balises.length - fermantes > 0)
				fiche.sautes.push(`employé hors balise : ${chemin}`);
		}
	}
	for (const [cible, chargeurs] of dynamiques) {
		for (const chargeur of chargeurs) {
			const lie = chargeur.endsWith('.svelte')
				? relies.has(`${cible}|${chargeur}`)
				: [...relies].some((r) => r.startsWith(`${cible}|`));
			if (!lie) composants.get(cible).sautes.push(`import() sans balise reliée : ${chargeur}`);
		}
	}
	return { composants, appels: total };
}

/** Les candidates : `{ composant: [prop…] }`, composants jugeables seulement. PURE. */
export function candidates(composants) {
	const sortie = {};
	for (const [chemin, f] of composants) {
		if (f.sautes.length || f.appels === 0) continue;
		const mortes = f.props.filter((p) => !f.passees.has(p.nom)).map((p) => p.nom);
		if (mortes.length) sortie[chemin.slice(COMPOSANTS.length)] = mortes;
	}
	return sortie;
}

/** Ce qui dépasse le plafond, et ce qui n'y a plus sa place. PURE. */
export function comparer(trouvees, plafond) {
	const neuves = [];
	const perimees = [];
	for (const [c, props] of Object.entries(trouvees))
		for (const p of props) if (!(plafond[c] ?? []).includes(p)) neuves.push(`${c} › ${p}`);
	for (const [c, props] of Object.entries(plafond))
		for (const p of props) if (!(trouvees[c] ?? []).includes(p)) perimees.push(`${c} › ${p}`);
	return { neuves, perimees };
}

/**
 * Combien de composants sont jugés, sans appel, ou sautés — par raison (la première
 * relevée). PURE. Un contrôle qui saute presque tout ne prouve rien : le plancher
 * `JUGES_MINIMUM` en dépend.
 */
export function bilan(composants) {
	const raisons = {};
	let juges = 0;
	let sansAppel = 0;
	for (const f of composants.values()) {
		if (f.sautes.length) {
			const r = f.sautes[0].split(' : ')[0];
			raisons[r] = (raisons[r] ?? 0) + 1;
		} else if (f.appels === 0) sansAppel++;
		else juges++;
	}
	return { juges, sansAppel, raisons };
}

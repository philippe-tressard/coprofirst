#!/usr/bin/env node
/**
 *  **L'espace qu'un bloc `{#if}` mange** (#2356, 30/10/2026).
 *
 *  ## Le défaut
 *
 *  Svelte 5 retire l'espace en TÊTE et en FIN de chaque branche d'un bloc (et en
 *  tête et en fin de chaque balise). Écrit ainsi :
 *
 *  ```svelte
 *  {prenom}{#if lot}
 *  	<span>— {lot}</span>{/if}
 *  ```
 *
 *  le retour à la ligne qui sépare `{#if lot}` du `<span>` disparaît, et l'écran
 *  lit « Philippe— Bât. 4 ». Le salut de l'accueil le faisait (« Prénom— Bât. …
 *  2ème· Copropriétaire »), trouvé à l'œil pendant un contrôle de la charte ; le
 *  relevé en a trouvé une quinzaine d'autres — un téléphone collé à un nom, une
 *  date collée à une flèche, « Fixe.Relues le ».
 *
 *  ⚠️ La forme est celle que Prettier écrit : pour lui, comme en HTML, un retour
 *  à la ligne vaut une espace. Pour Svelte 5, non. Ce qu'il coupe en deux lignes
 *  là où il y avait une espace est précisément ce qui la perd.
 *
 *  ## Ce que ce contrôle refuse
 *
 *  - **à l'ouverture** : `{#if}`, `{#each}` ou `{#key}` COLLÉ à ce qui le précède
 *    (un caractère, une expression, une balise fermée), dont la branche commence
 *    par un retour à la ligne suivi de texte, d'une expression ou d'une balise
 *    en ligne ;
 *  - **à la fermeture** : un `{/if}` ou `{/key}` précédé d'un retour à la ligne
 *    et COLLÉ au texte, à l'expression ou au bloc qui le suit.
 *
 *  Une espace en tête de branche est retirée, même écrite `&#32;` ; seule
 *  `&nbsp;`, insécable, y survit — et `{' '}` est refusé par ESLint
 *  (`svelte/no-useless-mustaches`). L'espace sécable se pose donc AVANT le
 *  bloc, où Svelte la garde entre deux nœuds : `{prenom} {#if lot}{lot}{/if}`.
 *  Devant un séparateur, c'est la constante de `#lib/separateurs` (ci-dessous).
 *  Un collage voulu (l'astérisque d'un libellé requis) s'écrit sur la ligne du bloc.
 *
 *  Ce qu'il laisse : un bloc précédé d'une espace (elle subsiste, entre deux
 *  nœuds), un bloc en tête d'élément (`<td>{#if …}` : rien avant), une branche
 *  qui commence par un élément de bloc, et `{:else}`, qu'on ne juge qu'avec son
 *  `{#if}` — limite connue : une branche `{:else}` d'un `{#if}` collé n'est pas
 *  vue. Les commentaires, `<script>` et `<style>` sont blanchis.
 *
 *  ## Le séparateur qui finit une ligne (#2360, 30/10/2026)
 *
 *  Même cause, autre symptôme : `{#if x}&nbsp;· {x}{/if}` — l'espace d'avant le
 *  séparateur ne pouvait s'écrire qu'insécable — ne laisse couper qu'APRÈS lui,
 *  et la ligne finit sur « · ». La règle du site : espace sécable avant,
 *  insécable après, écrites par `{SEPARATEUR.point|tiret|fleche}`
 *  (`#lib/separateurs`), dont l'espace part avec sa branche. Le contrôle refuse :
 *
 *  - **collé avant** : `&nbsp;` juste devant un séparateur suivi d'une espace
 *    sécable (`&nbsp;· x`, et `&nbsp;·&nbsp;` suivi d'un retour à la ligne) ;
 *  - **en tête de branche** : `{#if x}· x`, `{:else}— x` — Svelte retire
 *    l'espace d'avant, le séparateur colle au mot qui précède ;
 *  - **recopié** : `·&nbsp;` écrit à la main — la forme juste, mais une seconde
 *    écriture de la constante ;
 *  - **en tête d'élément en ligne** (#2362, 31/10/2026) : `<span class="lieu">· x</span>`
 *    — l'espace d'avant la balise est sécable, et la ligne se coupait après « · ».
 *    Les seize occurrences du dépôt sont passées à la constante.
 *
 *  - **dans le texte courant** (#2362, forme 1, 31/10/2026) : `{a} · {b}`, entre
 *    deux espaces sécables — le navigateur coupe souvent APRÈS lui. La détection
 *    vit dans `lib-separateurs-texte.mjs` ; les 198 occurrences du dépôt sont
 *    passées à la constante.
 *  - **dans une expression** (#3521, 14/12/2026) : `{x ? ` · ${x}` : ''}`,
 *    `{l.join(' · ')}` — la chaîne s'affiche comme le texte, et se coupe pareil.
 *    `OngletImportAcces` l'écrivait ainsi, invisible au contrôle ; le relevé en a
 *    trouvé vingt-trois, passés à la constante.
 *
 *  Ce qu'il laisse : `&nbsp;·&nbsp;` collé des deux côtés (la ligne ne s'y coupe
 *  pas), un séparateur en tête d'un composant (`<Badge>→ …</Badge>` : un
 *  pictogramme dans une étiquette, pas une phrase), et ce qui ne passe jamais à
 *  la ligne ou n'est pas du texte : `<option>`, `<title>`, `<textarea>`, `<pre>`,
 *  les attributs. ⚠️ Limite connue : la CLÉ d'une traduction (`$t('Du {debut} —
 *  illimité')`) n'est pas jugée — la convertir touche le catalogue anglais ; et un
 *  `<script>` ou un `.ts` qui compose une chaîne affichée plus loin n'est pas lu.
 *
 *  Lancer : node scripts/check-espace-blocs.mjs [--selftest]
 */
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import {
	EN_LIGNE,
	separateursDesExpressions,
	separateursDuTexte,
} from './lib-separateurs-texte.mjs';
import { controler } from './lib-source-unique.mjs';

//  Ouverture collée : un caractère non blanc juste avant le bloc, puis un retour
//  à la ligne, puis du texte ou une balise en ligne.
const OUVERTURE = new RegExp(
	String.raw`(?<=\S)\{#(?:if|each|key)\b[^}]*\}[ \t]*\r?\n\s*(?=[^\s<{]|\{[^#/:]|<(?:${EN_LIGNE})\b)`,
	'g',
);
//  Fermeture collée : un retour à la ligne avant `{/if}`, puis du texte, une
//  expression ou un autre bloc juste après.
const FERMETURE = /(?<=\S)[ \t]*\r?\n\s*\{\/(?:if|key)\}(?=[^\s<{]|\{[^/:])/g;

/** Les séparateurs d'une phrase (#2360). */
const SEP = '[—·→]';
//  Une espace sécable, puis ce qu'il sépare : du texte, une expression, une balise
//  en ligne. Un tiret seul devant `{:else}` est une valeur absente, pas un séparateur.
const PUIS_UN_MOT = String.raw`(?=\s+(?:[^\s<{]|\{[^#/:]|<(?:${EN_LIGNE})\b))`;
//  Collé avant : `&nbsp;` devant, une espace sécable après (au besoin après `&nbsp;`).
const COLLE_AVANT = new RegExp(String.raw`&nbsp;${SEP}(?:&nbsp;)?${PUIS_UN_MOT}`, 'g');
//  En tête de branche : l'espace d'avant est retirée par Svelte.
const TETE_DE_BRANCHE = new RegExp(
	String.raw`\{(?:#(?:if|each|key)|:else)\b[^}]*\}\s*${SEP}${PUIS_UN_MOT}`,
	'g',
);
//  Recopié : séparateur puis insécable, écrit à la main.
const RECOPIE = new RegExp(String.raw`(?<!&nbsp;)${SEP}&nbsp;`, 'g');
//  En tête d'élément en ligne (#2362) : `<span class="lieu">· {ou}</span>` — l'espace
//  d'avant la balise est sécable, celle d'après le séparateur aussi : la ligne se
//  coupe APRÈS lui. `<option>` n'en est pas : une liste ne coupe pas ses lignes.
const TETE_D_ELEMENT = new RegExp(
	String.raw`<(?:${EN_LIGNE})\b[^>]*>\s*${SEP}${PUIS_UN_MOT}`, // \s : déplié par prettier (#2900)
	'g',
);

/** Blanchit le contenu de `<script>` et `<style>`, longueurs et lignes conservées. PURE. */
function balisageSeul(texte) {
	return texte.replace(
		/(<(script|style)\b[^>]*>)([\s\S]*?)(<\/\2>)/g,
		(_, a, _b, corps, z) => a + corps.replace(/[^\n]/g, ' ') + z,
	);
}

/**
 *  Le caractère d'avant est-il la fin d'une balise OUVRANTE (`<td>`, `<span …>`) ?
 *  Le bloc est alors en tête d'élément : il n'y a rien à quoi coller. PURE.
 */
function apresBaliseOuvrante(texte, indice) {
	if (texte[indice - 1] !== '>') return false;
	const debut = texte.lastIndexOf('<', indice - 1);
	const balise = texte.slice(debut, indice);
	return debut >= 0 && !balise.startsWith('</') && !balise.endsWith('/>');
}

/** Les numéros des lignes où un bloc mange une espace. PURE. */
export function fautes(source) {
	const texte = balisageSeul(neutraliserCommentaires(source));
	const ligne = (i) => texte.slice(0, i).split('\n').length;
	const acc = [];
	for (const m of texte.matchAll(OUVERTURE)) {
		if (!apresBaliseOuvrante(texte, m.index)) acc.push(ligne(m.index));
	}
	for (const m of texte.matchAll(FERMETURE)) acc.push(ligne(m.index) + 1);
	for (const motif of [COLLE_AVANT, TETE_DE_BRANCHE, RECOPIE, TETE_D_ELEMENT]) {
		for (const m of texte.matchAll(motif)) acc.push(ligne(m.index + m[0].length - 1));
	}
	//  Le texte courant (#2362, forme 1) : « {a} · {b} », entre deux espaces sécables.
	for (const { fin } of separateursDuTexte(source)) acc.push(ligne(fin - 1));
	//  Dans une expression (#3521) : `{x ? ` · ${x}` : ''}`, `{l.join(' · ')}`.
	for (const { fin, cle } of separateursDesExpressions(source)) if (!cle) acc.push(ligne(fin - 1));
	return acc;
}

const cas = [
	//  Le défaut du ticket, tel qu'il était écrit : le bloc collé, et le séparateur
	//  en tête de `<span>` (#2362) — deux fautes.
	['<h1>{prenom}{#if lot}\n\t<span>— {lot}</span>{/if}</h1>', 2],
	['<h1>{a}{/if}{#if roles}\n\t<span>· {roles}</span>{/if}</h1>', 2],
	['Vient du <strong>{o}</strong>{#if ou}\n\tqui se change dans {ou}{/if}.', 1],
	['v{x}{#if y}\n\tmise à jour{/if}', 1],
	['{titre}{#if requis}\n\t*{/if}', 1],
	['<Icon />{#if n}\n\t({n}){/if}', 1],
	['{#each l as x}{x}{/each}{#each m as y}\n\ttexte{/each}', 1],
	//  La fermeture : la fin de branche est retirée, le texte d'après colle.
	['{#if a}\n\tfoo\n{/if}bar', 1],
	['{#if a}\n\tfoo\n{/if}{b}', 1],
	//  L'annuaire : « Bât. 3 -2e étage », le tiret collé au bloc suivant.
	['{#if a}\n\t-\n{/if}{#if b}2e étage{/if}', 1],
	//  Une expression en tête de branche colle aussi.
	['{a}{#if b}\n\t{c}{/if}', 1],
	//  Le séparateur qui finit une ligne (#2360) : la forme du ticket, telle qu'écrite.
	['v{x}{#if y}&nbsp;· mise à jour{/if}', 1],
	['{n}/{m}{#if t}&nbsp;· {t}{/if}', 1],
	['© {an}\n&nbsp;·&nbsp;\n<a href="/">site</a>', 1],
	['texte\n{#if a}\n\t· b{/if}', 1],
	['{#if a}{x}{:else}— {y}{/if}', 1],
	['{#each l as x}→ {x}{/each}', 1],
	['<h1>{prenom}\n{#if lot}<span>—&nbsp;{lot}</span>{/if}</h1>', 1],
	//  Les formes justes.
	['<h1>{prenom}{#if lot}<span>{SEPARATEUR.tiret}{lot}</span>{/if}</h1>', 0],
	['{n}/{m}{#if t}{SEPARATEUR.point}{t}{/if}', 0],
	['v{x}{#if e}&nbsp;·&nbsp;<a href="/">e</a>{/if}', 0],
	['<a href="/">GitHub&nbsp;→</a>', 0],
	['Fixe. {#if y}Relues le {y}{/if}', 0],
	['{titre}{#if requis}*{/if}', 0],
	['<td>{#if a}\n\tb{/if}</td>', 0],
	['<span class="x">{#if a}\n\tb{/if}</span>', 0],
	['<td>{#if vide}\n\t—\n{:else}{v}{/if}</td>', 0],
	//  En tête d'élément en ligne (#2362) : les formes du ticket, et leur conversion.
	['{date} <span class="lieu">· {cr.ou}</span>', 1],
	['{tel}<span\n\tclass="x"\n\t>· <a href="/">WhatsApp</a></span\n>', 1],
	['<strong>{n}</strong> <small>— par {auteur}</small>', 1],
	['{date} <span class="lieu">{SEPARATEUR.point}{cr.ou}</span>', 0],
	['<option value="a">— Aucun —</option>', 0],
	['<Badge teinte="x">→ {etat}</Badge>', 0],
	//  prettier-plugin-svelte 4.2 (#2900) ne colle plus `>` et `</` au contenu : Svelte 5
	//  retire l'espace au début et à la fin d'un élément, la forme dépliée est la même.
	['<Badge teinte="x">\n\t→ {etat}\n</Badge>', 0],
	['<span title="t">\n\t—\n</span>', 0],
	['{date} <span class="lieu">\n\t· {cr.ou}\n</span>', 1],
	['<td>\n\t{a}\n\t·\n\t<Badge>b</Badge>\n</td>', 1],
	//  Le texte courant (#2362, forme 1) : entre deux espaces sécables, il se coupe après.
	['{a} · {b}', 1],
	['<li>{e.qui} — {e.motif}</li>', 1],
	['<p>Admin → Services → WhatsApp</p>', 2],
	['<p>le nom — pas le nom commercial.</p>', 1],
	['<p>{n}\n\t· <code>x</code></p>', 1],
	['<td>{a}\n\t·\n\t<Badge>b</Badge></td>', 1],
	['{a}{SEPARATEUR.point}{b}', 0],
	['<svelte:head><title>Admin — {nom}</title></svelte:head>', 0],
	['<td> — </td>', 0],
	['<p title="a · b">x</p>', 0],
	//  Une chaîne d'une expression s'affiche aussi (#3521) : ce cas attendait 0 avant.
	["<p>{x ? 'a · b' : ''}</p>", 1],
	//  #3521 : le séparateur écrit à la main dans une expression, tel qu'OngletImportAcces l'écrivait.
	["/>{nom\n\t? ` · ${$t('locataire {nom}', { nom: n })}`\n\t: ''}{SEPARATEUR.point}{c}", 1],
	["<span>{l.join(' · ')}</span>", 1],
	["{periode ? `${periode} — ` : ''}{vide}", 1],
	["{#each l as a, i (a.id)}{i ? ' · ' : ''}<a href=\"/\">{a.n}</a>{/each}", 1],
	//  Les formes justes, et ce que la règle laisse : attribut, clé de traduction, `<option>`.
	["{nom ? `${SEPARATEUR.point}${nom}` : ''}{l.join(SEPARATEUR.point)}", 0],
	["<p title={l.join(' · ')}>x</p><X t={l.join(' · ')} />", 0],
	["<p>{$t('Du {debut} — illimité', { debut: d })}</p>", 0],
	["<option>{l.join(' · ')}</option>", 0],
	['<p>Suivant →</p>', 0],
	['<div>{a} ·\n<div>bloc</div></div>', 0],
	['{a}{#if b}\n\t<div>bloc</div>{/if}', 0],
	['{a}{#if b}\n\t{#if c}x{/if}{/if}', 0],
	['{#if a}\n\tfoo\n{/if}\nbar', 0],
	['{#if a}\n\tfoo\n{/if}<span>x</span>', 0],
	//  Commentaires, script et style ne comptent pas.
	['<!-- {a}{#if b}\n · c{/if} -->', 0],
	['<script>\nconst s = `x{#if y}\n · z`;\n</script>', 0],
];

process.exit(
	controler({
		racine: 'src',
		extensions: ['.svelte'],
		fautes,
		cas,
		ok: 'Aucun bloc {#if} ne mange l’espace voisine, aucun séparateur ne finit une ligne',
		ko: 'bloc(s) collé(s) au texte voisin, ou séparateur(s) laissé(s) en bout de ligne',
		conseil:
			"Poser l'espace AVANT le bloc (texte {#if x}…) ; un collage voulu s'écrit sur la ligne du bloc. Un séparateur s'écrit {SEPARATEUR.point|tiret|fleche} (#lib/separateurs) : sécable avant, insécable après.",
	}),
);

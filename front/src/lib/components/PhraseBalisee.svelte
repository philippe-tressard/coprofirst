<!--
  **Une phrase traduite, un mot mis en valeur** (#3333) — la règle et le pourquoi :
  `#lib/i18n/phrase.ts`.

  `phrase` est la phrase DÉJÀ traduite, ses variables laissées en place :
  `<PhraseBalisee phrase={$t('Saisissez l’{mot} à la main')} gras={{ mot: $t('identifiant d’API') }} />`.
  `gras` rend ses valeurs en `<strong>`, `code` en `<code>`, `italique` en `<em>`, `liens`
  en `<a href>` ; une valeur est du texte, jamais du HTML.

  Ce que la balise porte en plus (#3499) : un lien peut s'ouvrir ailleurs (`target`, `rel`)
  et garder son clic pour lui (`arreterPropagation`, le lien dans le libellé d'une case à
  cocher : sans lui, le clic coche la case) ; `langues` donne sa langue à une valeur qui
  reste en français dans une phrase traduite (`langues={{ chemin: 'fr' }}`, un chemin
  d'adresse du site). Un lien vers un PDF composé à la demande le dit pendant l'attente
  (`enCours`) et confie son clic à l'écran (`surClic`, `#lib/ouverture-pdf`, #4099).
-->
<script lang="ts">
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import { decouperPhrase } from '#lib/i18n/phrase.ts';

	type Valeur = string | number;
	type Lien = {
		href: string;
		texte: string;
		target?: string;
		rel?: string;
		arreterPropagation?: boolean;
		enCours?: boolean;
		surClic?: (e: MouseEvent) => void;
	};
	export let phrase: string;
	export let gras: Record<string, Valeur> = {};
	export let code: Record<string, Valeur> = {};
	export let italique: Record<string, Valeur> = {};
	export let liens: Record<string, Lien> = {};
	export let langues: Record<string, string> = {};

	$: morceaux = decouperPhrase(phrase, [gras, code, italique, liens].flatMap(Object.keys));

	function cliquer(lien: Lien, e: MouseEvent) {
		if (lien.arreterPropagation) e.stopPropagation();
		lien.surClic?.(e);
	}
</script>

{#each morceaux as m, i (i)}{#if m.nom === undefined}{m.texte}{:else if m.nom in gras}<strong
			lang={langues[m.nom]}
		>
			{gras[m.nom]}
		</strong>{:else if m.nom in code}<code lang={langues[m.nom]}>
			{code[m.nom]}
		</code>{:else if m.nom in italique}<em lang={langues[m.nom]}>
			{italique[m.nom]}
		</em>{:else}<a
			href={liens[m.nom].href}
			target={liens[m.nom].target}
			rel={liens[m.nom].rel}
			lang={langues[m.nom]}
			aria-busy={liens[m.nom].enCours}
			on:click={(e) => cliquer(liens[m.nom], e)}
		>
			{liens[m.nom].texte}{#if liens[m.nom].enCours}&nbsp;<IconeAttente enCours />{/if}
		</a>{/if}{/each}

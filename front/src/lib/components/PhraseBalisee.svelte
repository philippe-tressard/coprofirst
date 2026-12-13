<!--
  **Une phrase traduite, un mot mis en valeur** (#3333) — la règle et le pourquoi :
  `#lib/i18n/phrase.ts`.

  `phrase` est la phrase DÉJÀ traduite, ses variables laissées en place :
  `<PhraseBalisee phrase={$t('Saisissez l’{mot} à la main')} gras={{ mot: $t('identifiant d’API') }} />`.
  `gras` rend ses valeurs en `<strong>`, `code` en `<code>`, `italique` en `<em>`, `liens`
  en `<a href>` ; une valeur est du texte, jamais du HTML.
-->
<script lang="ts">
	import { decouperPhrase } from '#lib/i18n/phrase.ts';

	type Valeur = string | number;
	export let phrase: string;
	export let gras: Record<string, Valeur> = {};
	export let code: Record<string, Valeur> = {};
	export let italique: Record<string, Valeur> = {};
	export let liens: Record<string, { href: string; texte: string }> = {};

	$: morceaux = decouperPhrase(phrase, [gras, code, italique, liens].flatMap(Object.keys));
</script>

{#each morceaux as m, i (i)}{#if m.nom === undefined}{m.texte}{:else if m.nom in gras}<strong>
			{gras[m.nom]}
		</strong>{:else if m.nom in code}<code>{code[m.nom]}</code>{:else if m.nom in italique}<em>
			{italique[m.nom]}
		</em>{:else}<a href={liens[m.nom].href}>{liens[m.nom].texte}</a>{/if}{/each}

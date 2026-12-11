<!--
  Drapeau.svelte — le drapeau d'une langue, devant son nom dans le choix de la langue
  (Profil, `ChoixLangue`, demandé par Philippe le 10/12/2026, #3301).

  Un SVG dessiné, jamais un émoji : Windows rend l'émoji d'un drapeau en lettres (« FR »,
  « GB »). Décoratif (`aria-hidden`) : le nom de la langue, à côté, reste le libellé lu.
  Le drapeau du Royaume-Uni dit « English » (choix de Philippe). Ses couleurs sont celles
  des drapeaux, en jetons (`--color-drapeau-*`, `socle.css`), et ne suivent pas le thème ;
  un liseré le détache du fond, blanc compris.
-->
<script lang="ts">
	import type { Pays } from '#lib/i18n/index.ts';

	/** Le pays du drapeau : `fr` (France) ou `gb` (Royaume-Uni) — celui d'une langue se lit
	 *  dans `LANGUES_AFFICHEES` (`#lib/i18n`), jamais ici. */
	export let pays: Pays;
</script>

{#if pays === 'fr'}
	<svg class="drapeau" viewBox="0 0 3 2" aria-hidden="true" focusable="false">
		<rect class="bleu-fr" width="1" height="2" />
		<rect class="blanc" x="1" width="1" height="2" />
		<rect class="rouge-fr" x="2" width="1" height="2" />
	</svg>
{:else}
	<!--  La croix de saint André, puis celle de saint Georges : à cette taille, la
	      contre-hachure des diagonales rouges ne se voit pas, elle n'est pas dessinée. -->
	<svg
		class="drapeau"
		viewBox="0 0 60 30"
		preserveAspectRatio="xMidYMid slice"
		aria-hidden="true"
		focusable="false"
	>
		<rect class="bleu-gb" width="60" height="30" />
		<path class="trait blanc-trait" d="M0,0 L60,30 M60,0 L0,30" stroke-width="6" />
		<path class="trait rouge-gb-trait" d="M0,0 L60,30 M60,0 L0,30" stroke-width="2" />
		<path class="trait blanc-trait" d="M30,0 v30 M0,15 h60" stroke-width="10" />
		<path class="trait rouge-gb-trait" d="M30,0 v30 M0,15 h60" stroke-width="6" />
	</svg>
{/if}

<style>
	.drapeau {
		width: 1.35em;
		height: 0.9em;
		flex-shrink: 0;
		border-radius: 2px;
		box-shadow: 0 0 0 1px var(--color-border);
		vertical-align: -0.1em;
	}
	.bleu-fr {
		fill: var(--color-drapeau-bleu-fr);
	}
	.rouge-fr {
		fill: var(--color-drapeau-rouge-fr);
	}
	.blanc {
		fill: var(--color-drapeau-blanc);
	}
	.bleu-gb {
		fill: var(--color-drapeau-bleu-gb);
	}
	.trait {
		fill: none;
	}
	.blanc-trait {
		stroke: var(--color-drapeau-blanc);
	}
	.rouge-gb-trait {
		stroke: var(--color-drapeau-rouge-gb);
	}
</style>

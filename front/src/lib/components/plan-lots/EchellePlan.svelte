<!--
  L'échelle d'un plan (#3992) : un trait d'une longueur ronde et son nombre de mètres. Elle suit
  ce qu'on voit (`vue`) : agrandie, elle reste dans le même coin et à la même taille.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	import { t } from '#lib/i18n/index.ts';
	import type { Vue } from '#lib/plan/zoom.ts';
	import { fmtNombre } from '#lib/utils.ts';

	export let vue: Vue;
	/** La largeur du plan entier, en mètres : la longueur du trait en dépend. */
	export let etendue: number;
	/** La taille du texte, en mètres. */
	export let taille: number;

	$: barre = etendue >= 60 ? 20 : etendue >= 30 ? 10 : 5;
</script>

<g class="echelle" transform="translate({vue[0] + vue[2] * 0.03} {vue[1] + vue[3] - taille * 0.7})">
	<line x1="0" y1="0" x2={barre} y2="0" vector-effect="non-scaling-stroke" />
	<text x={barre + taille * 0.5} y="0" font-size={taille}>
		{$t('{n} m', { n: fmtNombre(barre) })}
	</text>
</g>

<style>
	.echelle {
		pointer-events: none;
	}
	line {
		stroke: var(--color-text);
		stroke-width: 2;
	}
	text {
		fill: var(--color-text);
		letter-spacing: 0;
		dominant-baseline: central;
	}
</style>

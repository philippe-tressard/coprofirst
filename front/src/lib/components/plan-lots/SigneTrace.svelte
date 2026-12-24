<!--
  Un signe posé sur le plan (#3999) : son pictogramme sur une pastille pleine, tourné quand il
  montre une direction, et son mot du côté que la flèche ne montre pas s'il en a un (« Sortie »). La lecture et l'éditeur le
  tracent par ce seul composant ; la légende dit le nom des autres.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	import type { NatureSigne } from '#lib/api/index.ts';
	import Icon from '#lib/components/Icon.svelte';
	import { pictogrammeDe } from '#lib/plan/signes.ts';

	export let nature: NatureSigne;
	export let point: [number, number];
	export let angle = 0;
	export let libelle: string;
	export let texte = '';
	/** La taille des noms du plan, en mètres, au zoom présent : la pastille garde sa taille à
	 *  l'écran, et approcher sépare deux signes voisins. */
	export let taille: number;
	export let allume = false;

	$: picto = pictogrammeDe(nature);
	$: rayon = taille * 0.5;
	$: cote = rayon * 1.4;
</script>

<g data-signe={nature} transform="translate({point[0]} {point[1]})">
	<title>{libelle}</title>
	<circle r={rayon} fill={picto.fond} class:allume vector-effect="non-scaling-stroke" />
	<g class="icone" transform="rotate({angle}) translate({-cote / 2} {-cote / 2})">
		<Icon name={picto.icone} size={cote} />
	</g>
	{#if texte}
		<text
			y={(rayon * 1.3 + taille * 0.5) * (angle === 180 ? -1 : 1)}
			font-size={taille}
			style:fill={picto.fond}
		>
			{texte}
		</text>
	{/if}
</g>

<style>
	circle {
		stroke: var(--color-sur-plein);
		stroke-width: 1.5;
	}
	circle.allume {
		stroke: var(--color-accent);
		stroke-width: 4;
	}
	.icone {
		color: var(--color-sur-plein);
		pointer-events: none;
	}
	text {
		font-weight: 600;
		letter-spacing: 0;
		text-anchor: middle;
		dominant-baseline: central;
		pointer-events: none;
		user-select: none;
	}
</style>

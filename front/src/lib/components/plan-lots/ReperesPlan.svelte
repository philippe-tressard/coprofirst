<!--
  Ce qui se lit PAR-DESSUS les zones d'un niveau, en lecture comme dans l'éditeur (#3992) :
  les portes du lot en valeur, en rouge gras (demande du 23/12/2026, #3990) — le couloir,
  tracé après le lot, en couvrirait la moitié — et la flèche d'entrée.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	import type { NiveauATracer, PointsPlan } from '#lib/api/index.ts';
	import { tracer } from '#lib/plan/trace.ts';
	import FlecheEntree from './FlecheEntree.svelte';

	export let seuils: PointsPlan[];
	export let entrees: NiveauATracer['entrees'];
	/** La taille des noms, en mètres. */
	export let tailleMax: number;
</script>

{#each seuils as s, i (i)}
	<polyline class="porte-allumee" points={tracer(s)} vector-effect="non-scaling-stroke" />
{/each}
{#each entrees as e, i (i)}
	<FlecheEntree
		depuis={e.depuis}
		vers={e.vers}
		libelle={e.libelle}
		discrete={!e.a_ce_niveau}
		taille={e.a_ce_niveau ? tailleMax : tailleMax * 0.6}
	/>
{/each}

<style>
	.porte-allumee {
		fill: none;
		stroke: var(--color-danger);
		stroke-width: 6;
		pointer-events: none;
	}
</style>

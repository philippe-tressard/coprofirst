<!--
  Les portes du lot en valeur, en rouge gras (demande du 23/12/2026, #3990). Elles se tracent
  PAR-DESSUS toutes les zones : le couloir, tracé après le lot, en couvrirait la moitié.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	import type { PointsPlan } from '#lib/api/index.ts';
	import { tracer } from '#lib/plan/trace.ts';

	export let seuils: PointsPlan[];
</script>

{#each seuils as s, i (i)}
	<polyline class="porte-allumee" points={tracer(s)} vector-effect="non-scaling-stroke" />
{/each}

<style>
	.porte-allumee {
		fill: none;
		stroke: var(--color-danger);
		stroke-width: 6;
		pointer-events: none;
	}
</style>

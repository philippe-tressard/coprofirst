<!--
  Ce qui se lit PAR-DESSUS les zones d'un niveau, en lecture comme dans l'éditeur (#3992) :
  les portes du lot en valeur, en rouge gras (demande du 23/12/2026, #3990) — le couloir,
  tracé après le lot, en couvrirait la moitié —, la flèche d'entrée et l'échelle.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	import type { NiveauATracer, PointsPlan } from '#lib/api/index.ts';
	import { tracer } from '#lib/plan/trace.ts';
	import { enMetres, type Vue } from '#lib/plan/zoom.ts';
	import EchellePlan from './EchellePlan.svelte';
	import FlecheEntree from './FlecheEntree.svelte';

	export let seuils: PointsPlan[];
	export let entrees: NiveauATracer['entrees'];
	export let vue: Vue;
	export let cadre: Vue;
	/** La taille des noms, en mètres. */
	export let tailleMax: number;
	/** La place du dessin à l'écran, en pixels. */
	export let largeur: number;
	export let hauteur: number;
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
<EchellePlan {vue} etendue={cadre[2]} taille={enMetres('echelle', vue, largeur, hauteur)} />

<style>
	.porte-allumee {
		fill: none;
		stroke: var(--color-danger);
		stroke-width: 6;
		pointer-events: none;
	}
</style>

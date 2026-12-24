<!--
  Une zone du plan (#3931) : sa forme teintée, les traits de ses portes, son libellé. La lecture
  (`PlanNiveau`) et l'éditeur (`ToileEditeur`) la tracent par ce seul composant ; les gestes sont
  chez eux, sur le `<g>` qui l'enveloppe.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	import type { PointsPlan } from '#lib/api/index.ts';
	import { teinteDe } from '#lib/plan/teintes.ts';
	import { INTERLIGNE, tailleLibelle, tracer } from '#lib/plan/trace.ts';

	export let points: PointsPlan;
	export let teinte: string;
	export let libelle = '';
	export let centre: [number, number];
	export let seuils: PointsPlan[] = [];
	export let allume = false;
	/** La plus grande taille d'un libellé, en mètres. */
	export let tailleMax: number;

	$: couleurs = teinteDe(teinte);
	$: texte = tailleLibelle(points, libelle, centre, tailleMax);
</script>

<polygon
	class="zone"
	class:allume
	class:murs={teinte === 'box'}
	points={tracer(points)}
	fill={couleurs.fond}
	stroke={couleurs.trait}
	vector-effect="non-scaling-stroke"
/>
{#each seuils as s, i (i)}
	<polyline class="porte" points={tracer(s)} vector-effect="non-scaling-stroke" />
{/each}
{#if libelle}
	<text
		class="libelle"
		class:sur-l-or={allume || teinte === 'mon_lot'}
		x={centre[0]}
		y={centre[1]}
		font-size={texte.taille}
		transform={texte.debout ? `rotate(-90 ${centre[0]} ${centre[1]})` : undefined}
	>
		{#each texte.lignes as ligne, i (i)}{i ? ' ' : ''}<tspan
				x={centre[0]}
				y={centre[1] + (i - (texte.lignes.length - 1) / 2) * INTERLIGNE * texte.taille}
			>
				{ligne}
			</tspan>{/each}
	</text>
{/if}

<style>
	.zone {
		stroke-width: 1.5;
		stroke-linejoin: round;
	}
	.zone.murs {
		stroke-width: 2.5;
	}
	/*  Une règle bat un attribut de présentation : l'allumage l'emporte sur la teinte. */
	.zone.allume {
		fill: var(--color-accent-plein);
		stroke: var(--color-text);
		stroke-width: 3.5;
	}
	.porte {
		fill: none;
		stroke: var(--color-text);
		stroke-width: 4;
		pointer-events: none;
	}
	.libelle {
		fill: var(--color-text);
		font-weight: 600;
		letter-spacing: 0;
		text-anchor: middle;
		dominant-baseline: central;
		pointer-events: none;
		user-select: none;
	}
	.libelle.sur-l-or {
		fill: var(--color-sur-accent);
	}
</style>

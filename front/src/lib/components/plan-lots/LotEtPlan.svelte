<!--
  Un de mes lots : ce qu'on en dit, et son plan à côté (#3990) — dessous quand la largeur manque.
  Sans plan dessiné, le texte prend toute la carte.
-->
<script lang="ts">
	import type { NiveauATracer } from '#lib/api/index.ts';
	import PlanDuLot from './PlanDuLot.svelte';

	export let lotId: number | null;
	export let niveaux: NiveauATracer[];
	export let erreur = '';
</script>

<div class="lot-et-plan">
	<div class="texte"><slot /></div>
	<div class="plan"><PlanDuLot {lotId} {niveaux} {erreur} /></div>
</div>

<style>
	.lot-et-plan {
		display: flex;
		flex-wrap: wrap;
		gap: 1.25rem 2rem;
	}
	.texte {
		flex: 1 1 16rem;
		min-width: 0;
	}
	.plan {
		flex: 2 1 min(24rem, 100%);
		min-width: 0;
	}
	.plan:empty {
		display: none;
	}
</style>

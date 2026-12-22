<!--
  Une **rangée** du schéma en coupe (#3855) : son intitulé (un étage, une circulation,
  « Non situés »), puis ses cases. Elle sert aux étages d'un bâtiment comme aux groupes
  d'un sous-sol : une seule forme de rangée dans tout le schéma.
-->
<script lang="ts">
	import type { CaseLotCoupe } from '#lib/api/index.ts';
	import CaseLotPlan from './CaseLotPlan.svelte';

	/** Vide : une rangée sans intitulé (« Non situés », que son bloc nomme déjà). */
	export let intitule = '';
	export let lots: CaseLotCoupe[];
	export let allumes: Set<number>;
</script>

<div class="rangee" class:sans-intitule={!intitule}>
	{#if intitule}<div class="intitule">{intitule}</div>{/if}
	<div class="cases">
		{#each lots as lot (lot.id)}
			<CaseLotPlan {lot} allume={allumes.has(lot.id)} />
		{/each}
	</div>
</div>

<style>
	.rangee {
		display: grid;
		grid-template-columns: 7.5rem 1fr;
		gap: 0.5rem;
		align-items: start;
		padding: 0.5rem 0;
		border-top: 1px solid var(--color-border);
	}
	.rangee.sans-intitule {
		grid-template-columns: 1fr;
	}
	.rangee:first-child {
		border-top: none;
	}
	.intitule {
		padding-top: 0.6rem;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.cases {
		display: flex;
		flex-wrap: wrap;
		gap: 0.375rem;
	}
	@media (max-width: 480px) {
		.rangee {
			grid-template-columns: 1fr;
			gap: 0.25rem;
		}
		.intitule {
			padding-top: 0;
		}
	}
</style>

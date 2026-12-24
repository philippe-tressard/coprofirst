<!--
  Une **rangée** du schéma en coupe (#3855) : son intitulé (un étage, une circulation,
  « Non situés »), puis ses cases. Elle sert aux étages d'un bâtiment comme aux groupes
  d'un sous-sol : une seule forme de rangée dans tout le schéma.

  La case est un lien vers la fiche ; ses photos (#3856) s'ouvrent par un bouton à côté d'elle.
-->
<script lang="ts">
	import type { CaseLotCoupe } from '#lib/api/index.ts';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { t } from '#lib/i18n/index.ts';
	import CaseLotPlan from './CaseLotPlan.svelte';

	/** Vide : une rangée sans intitulé (« Non situés », que son bloc nomme déjà). */
	export let intitule = '';
	export let lots: CaseLotCoupe[];
	export let allumes: Set<number>;
	/** Ouvre la visionneuse. */
	export let onVoir: (photos: string[]) => void;
</script>

<div class="rangee" class:sans-intitule={!intitule}>
	{#if intitule}<div class="intitule">{intitule}</div>{/if}
	<div class="cases">
		{#each lots as lot (lot.id)}
			<div class="lot-et-photos" class:avec-photos={lot.photos.length > 0}>
				<CaseLotPlan {lot} allume={allumes.has(lot.id)} />
				{#if lot.photos.length}
					<button
						type="button"
						class="voir"
						title={$t('Voir les photos de {lieu}', { lieu: lot.nom_du_lot })}
						aria-label={$t('Voir les photos de {lieu}', { lieu: lot.nom_du_lot })}
						on:click={() => onVoir(lot.photos)}
					>
						<IconeAction icone="camera" />
					</button>
				{/if}
			</div>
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
	.lot-et-photos {
		display: inline-flex;
		max-width: 100%;
	}
	/*  La case et son bouton font un seul bloc. */
	.avec-photos > :global(.case-lot) {
		border-radius: var(--radius) 0 0 var(--radius);
	}
	.voir {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 2.75rem;
		margin-left: -1px;
		border: 1px solid var(--color-border);
		border-radius: 0 var(--radius) var(--radius) 0;
		background: var(--color-surface);
		cursor: pointer;
	}
	.voir:focus-visible {
		outline: 2px solid var(--color-primary);
		outline-offset: 2px;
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

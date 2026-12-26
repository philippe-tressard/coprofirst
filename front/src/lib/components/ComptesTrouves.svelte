<!--
  **La liste des comptes trouvés** — un bouton par personne, on en retient une. Celle de
  `RechercheLocataire` (ses suggestions et ses résultats) et des acheteurs d'une vente (#4129).
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { t } from '#lib/i18n/index.ts';

	/** `detail` : ce qui distingue deux homonymes ; `inactif` : le compte attend son activation. */
	export let comptes: { id: number; nom: string; detail: string; inactif?: boolean }[];

	const dispatch = createEventDispatcher<{ choisir: number }>();
</script>

<ul class="comptes-trouves">
	{#each comptes as c (c.id)}
		<li>
			<button type="button" class="compte" on:click={() => dispatch('choisir', c.id)}>
				<span class="nom">{c.nom}</span>
				<span class="detail">{c.detail}</span>
				{#if c.inactif}
					<span class="badge badge-yellow en-attente">{$t('En attente')}</span>
				{/if}
			</button>
		</li>
	{/each}
</ul>

<style>
	.comptes-trouves {
		list-style: none;
		margin: 0.5rem 0 0;
		padding: 0;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		overflow: hidden;
	}
	li + li {
		border-top: 1px solid var(--color-border);
	}
	.compte {
		width: 100%;
		text-align: left;
		background: var(--color-bg);
		border: none;
		padding: 0.5rem 0.75rem;
		cursor: pointer;
		display: flex;
		align-items: center;
		gap: 0.75rem;
		flex-wrap: wrap;
		transition: background var(--duree-geste);
	}
	@media (hover: hover) and (pointer: fine) {
		.compte:hover {
			background: color-mix(in srgb, var(--color-primary) 6%, var(--color-bg));
		}
	}
	.nom {
		font-weight: 600;
		font-size: var(--fs-base);
	}
	.detail {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.en-attente {
		font-size: var(--fs-2xs);
	}
</style>

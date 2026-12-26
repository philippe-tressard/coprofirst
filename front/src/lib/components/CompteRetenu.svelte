<!--
  **Le compte retenu** d'une recherche de personne : son nom, ce qui le distingue, et le
  bouton qui le lâche. Le pendant de `ComptesTrouves`.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { t } from '#lib/i18n/index.ts';

	export let nom: string;
	export let detail: string;
	export let inactif = false;
	/** Ce que le bouton fait, au survol — « Changer de locataire ». */
	export let titreChanger: string;

	const dispatch = createEventDispatcher<{ changer: void }>();
</script>

<div class="compte-retenu">
	<div class="info">
		<span class="nom">✓ {nom}</span>
		<span class="detail">{detail}</span>
		{#if inactif}
			<span class="badge badge-yellow en-attente">{$t("En attente d'activation")}</span>
		{/if}
	</div>
	<button
		type="button"
		class="btn btn-xs btn-outline"
		on:click={() => dispatch('changer')}
		title={titreChanger}
	>
		✕ {$t('Changer')}
	</button>
</div>

<style>
	.compte-retenu {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		flex-wrap: wrap;
		margin-top: 0.4rem;
		padding: 0.45rem 0.6rem;
		background: color-mix(in srgb, var(--color-success) 8%, var(--color-bg));
		border: 1px solid color-mix(in srgb, var(--color-success) 35%, transparent);
		border-radius: var(--radius);
	}
	.info {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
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

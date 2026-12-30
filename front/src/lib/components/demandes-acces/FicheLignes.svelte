<!--
  Une fiche courte « libellé : valeur » d'une demande de badge (#4370) ; avec `copiable`, un
  bouton recopie chaque valeur là où elle se saisit une seconde fois.
-->
<script lang="ts">
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { copierTexte } from '#lib/presse-papiers.ts';

	export let lignes: [libelle: string, valeur: string][] = [];
	export let copiable = false;

	async function copier(libelle: string, valeur: string) {
		if (await copierTexte(valeur)) toast('success', $t('{libelle} : copié', { libelle }));
		else toast('error', $t('Copie impossible : sélectionnez le texte.'));
	}
</script>

<dl class="fiche">
	{#each lignes.filter(([, valeur]) => valeur) as [libelle, valeur] (libelle)}
		<div class="ligne">
			<dt>{libelle}</dt>
			<dd>{valeur}</dd>
			{#if copiable}
				<button
					type="button"
					class="btn-icon"
					aria-label={$t('Copier : {libelle}', { libelle })}
					title={$t('Copier')}
					on:click={() => copier(libelle, valeur)}
				>
					<IconeAction icone="copy" />
				</button>
			{/if}
		</div>
	{/each}
</dl>

<style>
	.fiche {
		margin: 0 0 0.6rem;
	}
	.ligne {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		padding: 0.3rem 0;
	}
	.ligne + .ligne {
		border-top: 1px solid var(--color-border);
	}
	dt {
		flex: 0 0 6rem;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	dd {
		flex: 1;
		min-width: 0;
		margin: 0;
		font-size: var(--fs-md);
		overflow-wrap: anywhere;
	}
</style>

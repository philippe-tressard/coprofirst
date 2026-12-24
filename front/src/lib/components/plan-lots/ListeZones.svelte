<!--
  Les zones d'un niveau, dans l'ordre où elles sont dessinées (#3931) : la même sélection que sur
  la toile, au clavier.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';
	import type { Forme } from '#lib/plan/formes.ts';

	export let formes: Forme[];
	/** La clé de la zone choisie. */
	export let choisie: number | null;
	export let habiller: (f: Forme) => { nom: string; libelle: string };
	export let onChoisir: (cle: number | null) => void;
</script>

<div role="group" aria-labelledby="zones-du-niveau">
	<span class="libelle-groupe" id="zones-du-niveau">{$t('Zones du niveau')}</span>
	<ul class="liste">
		{#each formes as f (f.cle)}
			{@const habit = habiller(f)}
			<li>
				<button
					class="ligne"
					aria-pressed={f.cle === choisie}
					on:click={() => onChoisir(f.cle === choisie ? null : f.cle)}
				>
					{#if f.nature === 'lot'}
						{f.lot_ids.length
							? $t('Lot {numero}', { numero: habit.libelle })
							: $t('Lot à attacher')}
					{:else}
						{habit.nom}
					{/if}
				</button>
			</li>
		{/each}
	</ul>
</div>

<style>
	.liste {
		max-height: 16rem;
		overflow-y: auto;
		margin: 0;
		padding: 0;
		list-style: none;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
	}
	.ligne {
		width: 100%;
		padding: 0.35rem 0.6rem;
		border: none;
		background: none;
		color: inherit;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}
	.ligne[aria-pressed='true'] {
		background: var(--color-info-fond);
		font-weight: 600;
	}
	@media (hover: hover) and (pointer: fine) {
		.ligne:hover {
			background: var(--color-bg);
		}
	}
</style>

<!--
  Le schéma en coupe de la résidence (#3855) : un bloc par bâtiment, du plus haut étage au
  rez-de-chaussée, puis les sous-sols par circulation, puis les lots que rien ne situe. Le
  serveur range (`GET /lots/schema-coupe`) ; l'écran rend. Ce n'est pas un plan : l'ordre des
  cases n'est pas leur position sur le palier, et l'écran le dit.
-->
<script lang="ts">
	import type { SchemaCoupe } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import RangeeLots from './RangeeLots.svelte';

	export let schema: SchemaCoupe;
	export let allumes: Set<number>;
</script>

<p class="aide">
	{$t(
		'Schéma, pas à l’échelle : les cases suivent les numéros, pas leur place sur le palier. Une case ouvre la fiche du lot.',
	)}
</p>

{#each schema.batiments as batiment (batiment.id)}
	<section class="card bloc">
		<h2>{batiment.libelle}</h2>
		{#each batiment.niveaux as niveau (niveau.etage ?? 'sans-etage')}
			<RangeeLots
				intitule={niveau.libelle || $t('Étage non renseigné')}
				lots={niveau.lots}
				{allumes}
			/>
		{/each}
	</section>
{/each}

{#each schema.sous_sols as niveau (niveau.etage)}
	<section class="card bloc">
		<h2>{niveau.libelle}</h2>
		{#each niveau.circulations as groupe (groupe.code ?? '')}
			<RangeeLots
				intitule={groupe.libelle || $t('Sans circulation')}
				lots={groupe.lots}
				{allumes}
			/>
		{/each}
	</section>
{/each}

{#if schema.non_situes.length}
	<section class="card bloc">
		<h2>{$t('Non situés')}</h2>
		<p class="aide">
			{$t('Bâtiment non renseigné : la fiche du lot dit ce qui manque.')}
		</p>
		<RangeeLots lots={schema.non_situes} {allumes} />
	</section>
{/if}

<style>
	.bloc {
		margin-top: 1rem;
	}
	.bloc h2 {
		margin: 0 0 0.25rem;
		font-size: var(--fs-lg);
	}
</style>

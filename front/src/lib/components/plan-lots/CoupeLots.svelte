<!--
  Le schéma en coupe de la résidence (#3855) : un bloc par bâtiment, du plus haut étage au
  rez-de-chaussée, puis les sous-sols par circulation, puis les lots que rien ne situe. Le
  serveur range (`GET /lots/schema-coupe`) ; l'écran rend. Ce n'est pas un plan : l'ordre des
  cases n'est pas leur position sur le palier, et l'écran le dit.

  Un sous-sol et ses places portent des photos (#3856), ouvertes ici dans la visionneuse.
-->
<script lang="ts">
	import type { CaseLotCoupe, SchemaCoupe, SousSolCoupe } from '#lib/api/index.ts';
	import Lightbox from '#lib/components/Lightbox.svelte';
	import { t } from '#lib/i18n/index.ts';
	import PhotosSousSol from './PhotosSousSol.svelte';
	import RangeeLots from './RangeeLots.svelte';

	export let schema: SchemaCoupe;
	export let allumes: Set<number>;

	/** Les photos ouvertes dans la visionneuse ; `null` : fermée. */
	let vues: string[] | null = null;
	const voir = (photos: string[]) => (vues = photos);

	function poser(niveau: SousSolCoupe, place: CaseLotCoupe | null, photos: string[]) {
		(place ?? niveau).photos = photos;
		schema = schema;
	}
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
				onVoir={voir}
			/>
		{/each}
	</section>
{/each}

{#each schema.sous_sols as niveau (niveau.etage)}
	<section class="card bloc">
		<PhotosSousSol
			{niveau}
			onVoir={voir}
			onChange={(place, photos) => poser(niveau, place, photos)}
		/>
		{#each niveau.circulations as groupe (groupe.code ?? '')}
			<RangeeLots
				intitule={groupe.libelle || $t('Sans circulation')}
				lots={groupe.lots}
				{allumes}
				onVoir={voir}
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
		<RangeeLots lots={schema.non_situes} {allumes} onVoir={voir} />
	</section>
{/if}

{#if vues}
	<Lightbox photos={vues} on:fermer={() => (vues = null)} />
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

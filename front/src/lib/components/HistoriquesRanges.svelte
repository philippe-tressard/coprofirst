<!--
  **Des historiques qui n'ont plus de carte où se lire**, rangés aux Archives : les baux
  supprimés (#3974), les lots loués sans bail et rendus (#4055), les locataires successifs d'un
  lot (#4323). Une carte par objet, ses gestes dessous — ou ses `lignes`, déjà rédigées. Se tait quand il n'y en a aucun ; un échec se dit.
-->
<script lang="ts" module>
	import type { GesteBail } from '#lib/api/index.ts';

	export interface HistoriqueRange {
		cle: string | number;
		lot_nom: string;
		/**  Ce qui situe l'objet : « supprimé le 19/12/2026 », le nom du locataire. */
		precision: string;
		historique?: GesteBail[];
		lignes?: string[];
	}
</script>

<script lang="ts">
	import { onMount } from 'svelte';
	import LignesHistoriqueBail from '#lib/components/LignesHistoriqueBail.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { messageErreur } from '#lib/erreurs.ts';

	export let titre: string;
	/**  Dit quand la lecture échoue. */
	export let echec: string;
	export let charger: () => Promise<HistoriqueRange[]>;

	let ranges: HistoriqueRange[] = [];
	let erreur = '';

	onMount(async () => {
		try {
			ranges = await charger();
		} catch (e) {
			erreur = messageErreur(e, echec);
		}
	});
</script>

{#if erreur}
	<p class="text-muted-md" role="alert">{erreur}</p>
{:else if ranges.length > 0}
	<SectionRepliee {titre} compte={ranges.length}>
		{#each ranges as r (r.cle)}
			<div class="card historique-range">
				<div class="titre-range">
					<span class="lbc-lot-badge">{r.lot_nom}</span>
					<span class="text-muted-sm">{r.precision}</span>
				</div>
				{#if r.historique}
					<LignesHistoriqueBail lignes={r.historique} />
				{:else}
					<ul class="lignes">
						{#each r.lignes ?? [] as ligne, rang (rang)}<li>{ligne}</li>{/each}
					</ul>
				{/if}
			</div>
		{/each}
	</SectionRepliee>
{/if}

<style>
	.historique-range {
		padding: 1rem;
		margin-bottom: 1rem;
	}
	.titre-range {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-bottom: 0.6rem;
	}
	.lignes {
		margin: 0;
		padding-left: 1.25rem;
		overflow-wrap: anywhere;
	}
</style>

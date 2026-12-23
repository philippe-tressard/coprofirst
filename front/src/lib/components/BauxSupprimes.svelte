<!--
  **Les baux qui n'existent plus, et leur historique** (#3974) : supprimé par le conseil, ou
  parti avec le compte de son bailleur, un bail n'a plus de carte où lire ce qui s'y est
  fait. Rendu aux Archives du bailleur, du conseil et du locataire — chacun par sa route.
  Se tait quand il n'y en a aucun ; un échec se dit.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import LignesHistoriqueBail from '#lib/components/LignesHistoriqueBail.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import type { BailSupprime } from '#lib/api/index.ts';
	import { fmtDateShort } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let charger: () => Promise<BailSupprime[]>;

	let baux: BailSupprime[] = [];
	let erreur = '';

	onMount(async () => {
		try {
			baux = await charger();
		} catch (e) {
			erreur = messageErreur(e, $t('Impossible de lire les baux supprimés'));
		}
	});
</script>

{#if erreur}
	<p class="text-muted-md" role="alert">{erreur}</p>
{:else if baux.length > 0}
	<SectionRepliee titre={$t('📁 Baux supprimés')} compte={baux.length}>
		{#each baux as b (b.bail_id)}
			<div class="card bail-supprime">
				<div class="titre-supprime">
					<span class="lbc-lot-badge">{b.lot_nom}</span>
					<span class="text-muted-sm">
						{$t('supprimé le {date}', { date: fmtDateShort(b.supprime_le) })}
					</span>
				</div>
				<LignesHistoriqueBail lignes={b.historique} />
			</div>
		{/each}
	</SectionRepliee>
{/if}

<style>
	.bail-supprime {
		padding: 1rem;
		margin-bottom: 1rem;
	}
	.titre-supprime {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-bottom: 0.6rem;
	}
</style>

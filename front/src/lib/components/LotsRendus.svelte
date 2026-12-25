<!--
  **Les lots loués sans bail, rendus ou retirés, et leur historique** (#4055) : sans bail, il
  n'y a pas de carte où lire le motif et le commentaire. Rendu au bailleur, au conseil et au
  locataire — chacun par sa route.
-->
<script lang="ts">
	import HistoriquesRanges from '#lib/components/HistoriquesRanges.svelte';
	import type { LotSansBail } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';

	export let charger: () => Promise<LotSansBail[]>;

	const lire = async () =>
		(await charger()).map((l) => ({ ...l, precision: l.locataire ? `👤 ${l.locataire}` : '' }));
</script>

<HistoriquesRanges
	titre={$t('📁 Lots rendus ou retirés, sans bail')}
	echec={$t('Impossible de lire les lots rendus')}
	charger={lire}
/>

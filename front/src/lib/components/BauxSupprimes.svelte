<!--
  **Les baux qui n'existent plus, et leur historique** (#3974) : supprimé par le conseil, ou
  parti avec le compte de son bailleur, un bail n'a plus de carte où lire ce qui s'y est
  fait. Rendu aux Archives du bailleur, du conseil et du locataire — chacun par sa route.
-->
<script lang="ts">
	import HistoriquesRanges from '#lib/components/HistoriquesRanges.svelte';
	import type { BailSupprime } from '#lib/api/index.ts';
	import { fmtDateShort } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';

	export let charger: () => Promise<BailSupprime[]>;

	const lire = async () =>
		(await charger()).map((b) => ({
			cle: b.bail_id,
			lot_nom: b.lot_nom,
			precision: $t('supprimé le {date}', { date: fmtDateShort(b.supprime_le) }),
			historique: b.historique,
		}));
</script>

<HistoriquesRanges
	titre={$t('📁 Baux supprimés')}
	echec={$t('Impossible de lire les baux supprimés')}
	charger={lire}
/>

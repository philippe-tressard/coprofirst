<!--
  **L'historique des lots loués sans bail** : sans bail, il n'y a pas de carte où le lire. Les
  lots rendus ou retirés, avec leur motif (#4055) ; et ce que le conseil y a décidé — un second
  locataire du même foyer, un compte rattaché (#4485). Rendu au bailleur, au conseil et au
  locataire, chacun par ses routes : l'écran dit qui lit, et rien de plus.
-->
<script lang="ts">
	import HistoriquesRanges from '#lib/components/HistoriquesRanges.svelte';
	import { bailleur as bailApi, type LotSansBail } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';

	const LECTURES = {
		bailleur: { rendus: bailApi.lotsRendus, decisions: bailApi.lotsSansBail },
		conseil: { rendus: bailApi.lotsRendusDuConseil, decisions: bailApi.lotsSansBailDuConseil },
		locataire: { rendus: bailApi.mesLotsRendus, decisions: bailApi.mesLotsSansBail },
	};

	export let lecteur: keyof typeof LECTURES;

	const nommes = (lire: () => Promise<LotSansBail[]>) => async () =>
		(await lire()).map((l) => ({ ...l, precision: l.locataire ? `👤 ${l.locataire}` : '' }));
</script>

<HistoriquesRanges
	titre={$t('📁 Lots rendus ou retirés, sans bail')}
	echec={$t('Impossible de lire les lots rendus')}
	charger={nommes(LECTURES[lecteur].rendus)}
/>
<HistoriquesRanges
	titre={$t('📁 Lots loués sans bail : décisions du conseil')}
	echec={$t('Impossible de lire les décisions du conseil')}
	charger={nommes(LECTURES[lecteur].decisions)}
/>

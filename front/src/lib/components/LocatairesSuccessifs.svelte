<!--
  **Les locataires qui se sont suivis sur un lot** (#4323), aux Archives des Baux de l'Espace CS :
  un lot par carte, du locataire en place au plus ancien. Celui qui louait sans bail y est aussi.
-->
<script lang="ts">
	import HistoriquesRanges from '#lib/components/HistoriquesRanges.svelte';
	import { locataires, type LocataireSuccessif } from '#lib/api/index.ts';
	import { fmtDateShort } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	/** « Nom · du … au … », avec ce qu'on sait des dates. */
	function ligne(l: LocataireSuccessif): string {
		const debut = l.depuis && fmtDateShort(l.depuis);
		const fin = l.jusqu_au && fmtDateShort(l.jusqu_au);
		const dates = l.en_place
			? debut
				? $t('depuis le {date}', { date: debut })
				: $t('en place')
			: debut && fin
				? $t('du {debut} au {fin}', { debut, fin })
				: fin
					? $t('jusqu’au {date}', { date: fin })
					: $t('parti, date inconnue');
		return l.nom_affiche + SEPARATEUR.point + dates;
	}

	const lire = async () =>
		(await locataires.successifs()).map((l) => ({
			cle: l.lot_id,
			lot_nom: l.lot_nom,
			precision: '',
			lignes: l.locataires.map(ligne),
		}));
</script>

<HistoriquesRanges
	titre={$t('👥 Locataires successifs, par lot')}
	echec={$t('Impossible de lire les locataires successifs')}
	charger={lire}
/>

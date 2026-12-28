<!--
  DateDeFin.svelte — 📅 le jour de fin d'un dossier clos depuis « À confirmer » (#4298).
  Proposé : le jour de la mise à confirmer ; on peut dire aujourd'hui, ou un autre
  jour depuis l'ouverture. La règle vit dans `api/app/utils/cloture_a_confirmer.py`.
-->
<script lang="ts">
	import { jourIso } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import type { SortieAConfirmer } from '#lib/stand-by.ts';

	export let idPrefixe: string;
	export let sortie: SortieAConfirmer;
	export let saisie: string;
</script>

<div class="field">
	<label for="{idPrefixe}-date-fin">{$t('Date de fin')}</label>
	<input
		id="{idPrefixe}-date-fin"
		type="date"
		min={jourIso(sortie.ouvert)}
		max={jourIso()}
		value={saisie || jourIso(sortie.depuis)}
		on:change={(e) => (saisie = e.currentTarget.value)}
	/>
</div>

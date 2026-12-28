<!--
  CaseStandBy.svelte — ⏸ mettre un dossier en stand-by, depuis le Suivi d'une Suite (#4298).
  Une pause, pas un état : le dossier reste chez la même personne, les relances
  s'arrêtent jusqu'à la date de reprise.
-->
<script lang="ts">
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { jourIso } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';

	export let idPrefixe: string;
	export let coche: boolean;
	export let reprise: string;
</script>

<label class="checkbox-field">
	<input type="checkbox" bind:checked={coche} />
	<span>⏸ {$t('En stand-by')}</span>
</label>
{#if coche}
	<div class="field">
		<label for="{idPrefixe}-reprise">
			{$t('Date de reprise')}<EtoileRequis vide={!reprise} />
		</label>
		<input
			id="{idPrefixe}-reprise"
			type="date"
			min={jourIso(new Date(Date.now() + 86_400_000))}
			bind:value={reprise}
			required
		/>
	</div>
{/if}

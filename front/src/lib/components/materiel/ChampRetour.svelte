<!--
  **Jusqu'à quand** une clé ou un matériel est en main (#4362) : un jour, ou « garde
  permanente » — le jeu de clés du gardien, celui de l'ascensoriste —, que rien ne rappelle.
  Rendu par les deux gestes qui le demandent : confier, et changer la date.
-->
<script lang="ts">
	import { jourIso } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';

	/** `AAAA-MM-JJ`. */
	export let jour: string;
	export let permanent = false;
	/** Unique sur la page. */
	export let id: string;
</script>

<div class="field">
	<label for="{id}-retour">{$t('Retour attendu le')}</label>
	<input
		id="{id}-retour"
		type="date"
		min={jourIso()}
		bind:value={jour}
		disabled={permanent}
		aria-describedby="{id}-aide"
	/>
</div>
<label class="case">
	<input type="checkbox" bind:checked={permanent} />
	{$t('Garde permanente')}
</label>
<p class="aide" id="{id}-aide">
	{permanent
		? $t('Aucune date, aucun rappel : il reste en main tant que personne ne le rend.')
		: $t(
				'Passé ce jour, un rappel part : à la personne si elle a un compte, sinon à qui l’a confié.',
			)}
</p>

<style>
	.field {
		margin-top: 0.75rem;
	}
</style>

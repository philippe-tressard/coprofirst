<!--
  Le code court qu'affiche un appareil à appairer (#2770, #3182) — l'écran de hall de
  l'Espace CS et la TV du profil le saisissent par ce champ, et nulle part ailleurs.
  Il se lit lettre à lettre, comme l'appareil l'affiche (`BCDF-GHJK`) ; la règle des
  lettres vit dans `#lib/appairage`.
-->
<script lang="ts">
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { LONGUEUR_CODE, lettresDuCode } from '#lib/appairage.ts';

	export let id: string;
	export let libelle: string;
	export let value = '';
</script>

<div class="field">
	<label for={id}>
		{libelle}<EtoileRequis vide={lettresDuCode(value).length !== LONGUEUR_CODE} />
	</label>
	<input
		{id}
		class="champ-code"
		type="text"
		bind:value
		autocomplete="off"
		autocapitalize="characters"
		spellcheck="false"
		maxlength="12"
		placeholder="BCDF-GHJK"
	/>
</div>

<style>
	.champ-code {
		font-family: monospace;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		max-width: 14rem;
	}
</style>

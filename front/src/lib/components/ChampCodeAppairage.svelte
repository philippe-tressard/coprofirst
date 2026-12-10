<!--
  Le code court qu'affiche une TV à appairer (#3182) — le profil le saisit par ce champ, et
  nulle part ailleurs (l'écran de hall de l'Espace CS l'employait aussi, coupé par #3183).
  Il se lit lettre à lettre, comme l'appareil l'affiche (`BCDF-GHJK`) ; la règle des
  lettres vit dans `#lib/appairage`.
-->
<script lang="ts">
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { LONGUEUR_CODE, lettresDuCode } from '#lib/appairage.ts';

	/** Un code tel que la TV l'affiche : un exemple de forme, pas un texte à traduire. */
	const EXEMPLE_CODE = 'BCDF-GHJK';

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
		placeholder={EXEMPLE_CODE}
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

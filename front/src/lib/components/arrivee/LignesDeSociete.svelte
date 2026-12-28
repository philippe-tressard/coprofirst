<!--
  Les lots que le fichier du syndic met au nom de la société déclarée (#4130) : le nom d'une
  société est public, ces lots se proposent.
-->
<script lang="ts">
	import type { LigneProposee } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import LignesProposees from './LignesProposees.svelte';

	export let lignes: LigneProposee[];
	export let retenues: Set<number>;
</script>

<LignesProposees
	{lignes}
	bind:retenues
	intitule={$t('Lots au nom de la société déclarée')}
	phrase={$t(
		'Le fichier du syndic met ces lots au nom de cette société. Cochez ceux qui sont à cette personne :',
	)}
/>

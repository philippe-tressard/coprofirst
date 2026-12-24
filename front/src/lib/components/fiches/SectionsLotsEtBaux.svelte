<!--
  Les sections « Lots et liens » et « Baux » de la fiche d'une personne, inscrite ou sans
  compte (#3972) : les mêmes tables, écrites une fois.
-->
<script lang="ts">
	import type { FichePersonne, FicheSansCompte } from '#lib/api/index.ts';
	import type { SectionDeFiche } from '#lib/fiches.ts';
	import PlansDesLots from './PlansDesLots.svelte';
	import SectionFiche from './SectionFiche.svelte';
	import TableBauxFiche from './TableBauxFiche.svelte';
	import TableLotsFiche from './TableLotsFiche.svelte';

	export let fiche: Pick<FichePersonne | FicheSansCompte, 'lots' | 'baux'>;
	export let sections: SectionDeFiche[];
</script>

<SectionFiche {sections} code="lots">
	<TableLotsFiche lots={fiche.lots} />
	{#if fiche.lots.length}<PlansDesLots lots={fiche.lots} />{/if}
</SectionFiche>

<SectionFiche {sections} code="baux">
	<TableBauxFiche baux={fiche.baux} />
</SectionFiche>

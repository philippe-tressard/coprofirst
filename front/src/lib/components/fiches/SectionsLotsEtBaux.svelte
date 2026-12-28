<!--
  Les sections « Lots et liens » et « Baux » de la fiche d'une personne, inscrite ou sans
  compte (#3972), ou de celle qui lit la sienne (`soi`, #4026) : les mêmes tables, écrites
  une fois. Le `slot` : ce que l'appelant ajoute sous les lots.
-->
<script lang="ts">
	import type { FichePersonne, FicheSansCompte, MaFiche } from '#lib/api/index.ts';
	import type { SectionDeFiche } from '#lib/fiches.ts';
	import PlansDesLots from './PlansDesLots.svelte';
	import SectionFiche from './SectionFiche.svelte';
	import TableBauxFiche from './TableBauxFiche.svelte';
	import TableLotsFiche from './TableLotsFiche.svelte';

	export let fiche: Pick<FichePersonne | FicheSansCompte | MaFiche, 'lots' | 'baux'>;
	export let soi = false;
	export let sections: SectionDeFiche[];
</script>

<SectionFiche {sections} code="lots">
	<TableLotsFiche lots={fiche.lots} {soi} />
	{#if fiche.lots.length}<PlansDesLots lots={fiche.lots} {soi} />{/if}
	<slot />
</SectionFiche>

<SectionFiche {sections} code="baux">
	<TableBauxFiche baux={fiche.baux} {soi} />
</SectionFiche>

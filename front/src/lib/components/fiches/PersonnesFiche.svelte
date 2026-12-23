<!--
  **Plusieurs personnes dans une cellule de fiche** — les occupants ou les copropriétaires
  d'un lot, les porteurs d'un badge : un nom par ligne, chacun vers SA fiche.
-->
<script lang="ts">
	import type { PersonneLiee } from '#lib/api/index.ts';
	import PersonneFiche from './PersonneFiche.svelte';

	export let personnes: PersonneLiee[];
</script>

{#each personnes as personne, i (personne.id ?? personne.nom)}
	{#if i > 0}<br />{/if}<PersonneFiche {personne} />
{/each}

<!--
  **Plusieurs personnes dans une cellule de fiche** — les occupants ou les copropriétaires
  d'un lot, les porteurs d'un badge : un nom par ligne, chacun vers SA fiche.
-->
<script lang="ts">
	import type { PersonneNommee } from '#lib/api/index.ts';
	import PersonneFiche from './PersonneFiche.svelte';

	export let personnes: (PersonneNommee & { id?: number | null })[];
</script>

<!--  Le rang dans la clé : deux homonymes sans numéro la partageraient (écran figé). -->
{#each personnes as personne, i (`${personne.id ?? personne.nom}-${i}`)}
	{#if i > 0}<br />{/if}<PersonneFiche {personne} />
{/each}

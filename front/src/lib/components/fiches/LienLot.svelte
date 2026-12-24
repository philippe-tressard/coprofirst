<!--
  **Un lot NOMMÉ dans une fiche** (#3780) : le nom, lien vers la fiche du lot — celle du
  conseil. Sur la fiche qu'une personne lit d'elle-même (`soi`, #4026), le nom seul : la
  fiche d'un lot ne lui est pas ouverte.
-->
<script lang="ts">
	import { versFiche } from '#lib/fiches.ts';
	import { lieu } from '#lib/lieu.svelte.ts';

	export let id: number | null;
	export let nom: string | null;
	export let soi = false;
</script>

{#if id && !soi}
	<a href={versFiche($lieu.url, 'lot', id)}>{nom ?? '—'}</a>
{:else}
	{nom ?? '—'}
{/if}

<!--
  **« Où se trouve mon lot »** (#3990) : l'étage d'un de MES lots, le mien en couleur, les autres
  muets. Rien ne s'affiche pour un lot que personne n'a dessiné — les sous-sols, un bâtiment pas
  encore saisi — ; un plan qui n'a pas pu se lire, lui, le dit.

  L'appelant lit les niveaux une fois pour l'écran (`plan.mesNiveaux`) et les passe : le composant
  ne garde rien d'un compte à l'autre.
-->
<script lang="ts">
	import type { NiveauATracer } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import { portionsDesLots } from '#lib/plan/portions.ts';
	import NiveauSitue from './NiveauSitue.svelte';

	export let lotId: number | null;
	export let niveaux: NiveauATracer[];
	/** Non vide : les niveaux n'ont pas pu se lire. */
	export let erreur = '';

	//  Un duplex est dessiné sur deux étages : les deux se montrent.
	$: allumes = new Set(lotId === null ? [] : [lotId]);
	$: siens = niveaux
		.filter((n) => lotId !== null && n.lots.includes(lotId))
		.flatMap((n) => portionsDesLots(n, allumes));
</script>

{#if erreur}
	<p class="echec" role="alert">
		{$t('Le plan de votre étage n’a pas pu être chargé : {erreur}', { erreur })}
	</p>
{:else}
	{#each siens as niveau (`${niveau.id}-${niveau.batiment_id}`)}
		<NiveauSitue titre={$t('Où se trouve mon lot')} {niveau} {allumes} fiches={false} />
	{/each}
{/if}

<style>
	.echec {
		margin: 1.25rem 0 0;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
</style>

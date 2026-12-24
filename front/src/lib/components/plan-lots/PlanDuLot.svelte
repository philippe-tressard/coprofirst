<!--
  **« Où se trouve mon lot »** (#3990) : l'étage d'un de MES lots, le mien en couleur, les autres
  muets. Rien ne s'affiche pour un lot que personne n'a dessiné — les sous-sols, un bâtiment pas
  encore saisi — ; un plan qui n'a pas pu se lire, lui, le dit.

  L'appelant lit les niveaux une fois pour l'écran (`plan.mesNiveaux`) et les passe : le composant
  ne garde rien d'un compte à l'autre.
-->
<script lang="ts">
	import type { NiveauATracer } from '#lib/api/index.ts';
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let lotId: number | null;
	export let niveaux: NiveauATracer[];
	/** Non vide : les niveaux n'ont pas pu se lire. */
	export let erreur = '';

	//  Un duplex est dessiné sur deux étages : les deux se montrent.
	$: siens = niveaux.filter((n) => lotId !== null && n.lots.includes(lotId));
	$: allumes = new Set(lotId === null ? [] : [lotId]);
</script>

{#if erreur}
	<p class="echec" role="alert">
		{$t('Le plan de votre étage n’a pas pu être chargé : {erreur}', { erreur })}
	</p>
{:else}
	{#each siens as niveau (niveau.id)}
		<section aria-label={$t('Où se trouve mon lot')}>
			<h3>
				{$t('Où se trouve mon lot')}
				<strong class="lieu">{niveau.batiment}{SEPARATEUR.point}{niveau.libelle}</strong>
			</h3>
			<ChargementDiffere charger={() => import('./PlanNiveau.svelte')}>
				{#snippet contenu(PlanNiveau)}
					<PlanNiveau {niveau} {allumes} fiches={false} />
				{/snippet}
			</ChargementDiffere>
		</section>
	{/each}
{/if}

<style>
	/*  Sous ce qu'on dit du lot, sur toute la largeur de sa carte (arbitrage du 23/12/2026). */
	section,
	.echec {
		margin-top: 1.25rem;
	}
	section:first-child {
		margin-top: 0;
	}
	h3 {
		margin: 0 0 0.6rem;
		font-size: var(--fs-base);
		font-weight: 600;
	}
	/*  L'étage se lit avant le dessin (demande du 24/12/2026, #3999). */
	.lieu {
		display: block;
		margin-top: 0.3rem;
		font-size: var(--fs-titre);
		font-weight: 700;
		color: var(--color-primary);
	}
	.echec {
		margin-bottom: 0;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
</style>

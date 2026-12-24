<!--
  Un niveau du plan et ce qu'il situe : le titre, le bâtiment et l'étage en gras, le dessin. Le
  cadre est le même dans « Mes lots » (`PlanDuLot`, #3990) et sur la fiche d'une personne
  (`PlansDesLots`).

  L'étage se lit avant le dessin (demande du 24/12/2026, #3999).
-->
<script lang="ts">
	import type { NiveauATracer } from '#lib/api/index.ts';
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let titre: string;
	/** Le rang du titre dans la page : sous une section titrée en h3, un h4. */
	export let rang: 'h3' | 'h4' = 'h3';
	export let niveau: NiveauATracer;
	/** Les lots situés. */
	export let allumes: Set<number>;
	/** Toucher un lot propose sa fiche : au conseil seulement. */
	export let fiches: boolean;
	/** Ouvrir au plus près des lots situés. */
	export let viser: number[] = [];
</script>

<section aria-label={titre}>
	<svelte:element this={rang} class="titre">
		{titre}
		<span class="lieu">{niveau.batiment}{SEPARATEUR.point}{niveau.libelle}</span>
	</svelte:element>
	<ChargementDiffere charger={() => import('./PlanNiveau.svelte')}>
		{#snippet contenu(PlanNiveau)}
			<PlanNiveau {niveau} {allumes} {viser} {fiches} />
		{/snippet}
	</ChargementDiffere>
</section>

<style>
	/*  Sous ce qu'on dit du lot, sur toute la largeur de sa carte (arbitrage du 23/12/2026). */
	section {
		margin-top: 1.25rem;
	}
	section:first-child {
		margin-top: 0;
	}
	.titre {
		margin: 0 0 0.6rem;
		font-size: var(--fs-base);
		font-weight: 600;
	}
	.lieu {
		display: block;
		margin-top: 0.3rem;
		font-size: var(--fs-titre);
		font-weight: 700;
		color: var(--color-primary);
	}
</style>

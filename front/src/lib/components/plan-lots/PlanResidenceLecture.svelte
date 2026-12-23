<!--
  Espace CS › Plan des lots — **le plan à l'échelle** de la résidence (#3930), au-dessus du
  schéma en coupe : les parcelles et les bâtiments rattachés, tels que l'administration les a
  situés (Admin › Lots). Tant que la résidence n'est pas située, rien ne s'affiche : le
  schéma en coupe reste la vue de toujours.

  Les points arrivent prêts à tracer (`GET /plan`) ; l'écran ne calcule rien.
-->
<script lang="ts">
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { formesDuPlan, planLuAuMontage } from '#lib/plan-lots.ts';
	import DessinPlan from './DessinPlan.svelte';

	const lu = planLuAuMontage($t('Impossible de lire le plan de la résidence'));
	$: plan = $lu.plan;
	$: formes = formesDuPlan(plan, false);
</script>

<EtatListe
	chargement={$lu.chargement}
	erreur={$lu.erreur}
	titreErreur={$t('Impossible d’afficher le plan')}
>
	{#if plan?.situe}
		<section class="plan-residence" aria-label={$t('Plan de la résidence')}>
			<DessinPlan
				largeur={plan.largeur}
				hauteur={plan.hauteur}
				{formes}
				source={plan.source}
				description={$t('Le contour des bâtiments de la résidence, à l’échelle.')}
			/>
		</section>
	{/if}
</EtatListe>

<style>
	.plan-residence {
		margin-bottom: 1rem;
	}
</style>

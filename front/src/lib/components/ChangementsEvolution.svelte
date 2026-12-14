<!--
  Ce qu'une entrée du fil a CHANGÉ au dossier : son changement d'état, et le périmètre
  qu'elle précise (#497).

  Extrait de `RubriqueHistorique` le 14/12/2026 (#3499) : le fil était à 499 lignes, et
  sa phrase « Périmètre précisé : … » ne pouvait se recomposer sans le faire déborder.
  Les deux faits sont de même nature — ce que l'entrée a changé —, ce qui en fait une
  notion, et non un morceau découpé pour passer sous le plafond.
-->
<script lang="ts">
	import type { TicketEvolution } from '#lib/api/types.ts';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let evol: TicketEvolution;
	/** Libellés du workflow — `STATUT_TICKET_LABELS` et rien d'autre (#415). */
	export let statutLabels: Record<string, string> = {};
</script>

{#if evol.type === 'etat'}
	<span class="evol-text">
		{$t('Statut :')}
		<strong>
			{statutLabels[evol.ancien_statut ?? '']
				? $t(statutLabels[evol.ancien_statut ?? ''])
				: $t('Aucun')}
		</strong>{SEPARATEUR.fleche}<strong>
			{$t(statutLabels[evol.nouveau_statut ?? ''] || (evol.nouveau_statut ?? ''))}
		</strong>
	</span>
{/if}

<!--  Le périmètre PRÉCISÉ par cette entrée (#497). Il se lit sur la même
      ligne que le changement d'état, parce que c'est le même genre de
      fait : ce que cette entrée a changé au dossier.
      🔹 = périmètre logique, jamais 📍 qui désigne un lieu physique. Et
      il est TOUJOURS affiché quand l'entrée en déclare un, même s'il
      vaut « résidence » — la règle « pas de badge sur le périmètre par
      défaut » vaut pour l'ÉTAT d'un objet, pas pour un CHANGEMENT :
      élargir un ticket à toute la résidence est un fait qui se dit. -->
{#if evol.perimetre_cible?.length}
	<span class="evol-text evol-perimetre">
		<PhraseBalisee
			phrase={$t('Périmètre précisé : {perimetre}')}
			gras={{ perimetre: `🔹 ${evol.perimetre_precise_libelle ?? ''}` }}
		/>
	</span>
{/if}

<style>
	.evol-text {
		color: var(--color-text);
		line-height: 1.5;
	}
	/*  Le périmètre précisé se lit SOUS le changement d'état quand les deux sont
	    là : deux faits, deux lignes, plutôt qu'une phrase qui les enchaîne. */
	.evol-perimetre {
		display: block;
		margin-top: 0.15rem;
	}
</style>

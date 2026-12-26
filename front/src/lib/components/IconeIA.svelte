<!--
  IconeIA.svelte — l'icône d'un geste qui LANCE un traitement de l'assistant IA :
  ✨ au repos, ⏳ qui clignote tant que le traitement tourne.

  ## Pourquoi (17/10/2026, demandé par l'utilisateur)

  > « il y a cet icone ✨ qui se transforme en ⏳ quand le traitement est en
  >   cours ; standardise partout le principe, est-il possible de le faire
  >   clignoter ? »

  Six gestes lancent l'assistant (description, synthèse de contrat, synthèse
  d'affaire, résumé des affaires en cours, tarif d'un modèle…), et chacun disait
  l'attente à sa façon : ✨ émoji qui devenait ⏳ émoji, étincelle au trait qui
  devenait sablier au trait, étincelle émoji qui pulsait, ou rien du tout — un
  appel de dix secondes ne se distinguait pas d'un clic perdu. Un appel à
  l'assistant dure plusieurs secondes et se FACTURE : on ne doit pas être tenté
  de cliquer deux fois.

  ## Ce que le composant porte, et ce qu'il laisse au bouton

  - ✨ (`sparkles`), **au trait** comme toute action du site (`IconeAction`,
    `ux-patterns` §3), qui ne se dit que de l'assistant ;
  - ⏳, son clignotement et sa couleur viennent d'`IconeAttente` : la même attente
    que celle d'un PDF en préparation (#4099).

  Le bouton garde ce qui est à lui : son libellé, `aria-busy={enCours}` (que
  `npm run lint:geste-ia` exige) et son `disabled`. ✨ hors bouton — la MARQUE
  « rédigé avec l'assistant » — reste `MarqueIA`, qui ne clignote jamais.
-->
<script lang="ts">
	import IconeAction from '#lib/components/IconeAction.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';

	/** Vrai pendant l'appel à l'assistant : ✨ devient ⏳, qui clignote. */
	export let enCours: boolean;
</script>

<span class="icone-ia">
	<IconeAttente {enCours}><IconeAction icone="sparkles" /></IconeAttente>
</span>

<style>
	.icone-ia {
		display: inline-flex;
	}
	/*  Dans un bouton qui PARLE (`.btn` : « Relancer », « Poser la question »),
	    l'icône prend la couleur de son texte — le gris d'`IconeAction` est fait
	    pour l'icône seule. */
	:global(.btn) .icone-ia :global(.icone-action) {
		color: inherit;
	}
</style>

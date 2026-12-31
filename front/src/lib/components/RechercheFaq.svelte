<!--
  RechercheFaq.svelte — le champ de recherche de la FAQ, et ce qu'il a trouvé (#4428).

  La page garde la saisie (elle la vide quand on crée une question) et la règle
  (`chercherDansLaFaq`, `#lib/faq`) ; ce composant ne fait que les montrer.
-->
<script lang="ts">
	import BilanRecherche from '#lib/components/BilanRecherche.svelte';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { t, tn } from '#lib/i18n/index.ts';

	/** La saisie, liée. */
	export let recherche = '';
	/** Combien de questions la recherche a retenues. */
	export let trouvees: number;
</script>

<ReglagesListe>
	<ChampRecherche
		id="recherche-faq"
		bind:valeur={recherche}
		placeholder={$t('Badge, encombrants, chauffage…')}
		dans={$t('questions, réponses et catégories')}
	/>
</ReglagesListe>
{#if recherche.trim()}
	<BilanRecherche bind:recherche>
		{trouvees
			? $tn('{n} question trouvée', '{n} questions trouvées', trouvees)
			: $t('Aucune question ne correspond.')}
	</BilanRecherche>
{/if}

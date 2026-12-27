<!--
  Les lots que le fichier du syndic met au seul NOM DE FAMILLE de la personne (#4231). Un foyer
  n'y est souvent qu'à un prénom, et deux familles portent parfois le même nom : le conseil dit
  lesquels sont les siens, à la validation du compte ou sur sa fiche.

  Le composant lit la liste ; `retenus` vaut `null` tant qu'elle n'est pas montrée — le serveur
  dit alors au conseil qu'il reste des lots à confirmer.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { arrivees, type LigneProposee } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import LignesProposees from './LignesProposees.svelte';

	export let compteId: number;
	export let retenus: Set<number> | null = null;
	/** Ce qui reste proposé : l'appelant l'écrit après un rattachement. */
	export let lignes: LigneProposee[] | null = null;

	let erreur = '';
	let coches = new Set<number>();
	$: retenus = lignes ? coches : null;

	onMount(async () => {
		try {
			lignes = await arrivees.lotsDuNom(compteId);
		} catch (e) {
			erreur = messageErreur(e, $t('Les lots à ce nom de famille n’ont pas pu être lus.'));
		}
	});
</script>

{#if erreur}
	<p class="muted" role="status">{erreur}</p>
{:else if lignes}
	<LignesProposees
		{lignes}
		bind:retenues={coches}
		intitule={$t('Lots à ce nom de famille')}
		phrase={$t(
			'Le fichier du syndic met ces lots à ce nom de famille, sans nommer cette personne en entier. Cochez ceux qui sont à elle :',
		)}
	/>
{/if}

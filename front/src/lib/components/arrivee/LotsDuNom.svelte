<!--
  Les lots que le nom de la personne ne suffit pas à lui attribuer (#4231) : le fichier du syndic
  n'y met que son nom de famille, ou quelqu'un d'autre a le même nom et le même prénom. Le conseil
  dit lesquels sont les siens, à la validation du compte ou sur sa fiche, en lisant qui d'autre
  porte ce nom et avec quels lots.

  Le composant lit la liste ; `retenus` vaut `null` tant qu'elle n'est pas montrée — le serveur
  dit alors au conseil qu'il reste des lots à confirmer.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { arrivees, type LotsAuNom } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { apresListePerimee } from '#lib/lots-perimes.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import LignesProposees from './LignesProposees.svelte';

	export let compteId: number;
	export let retenus: Set<number> | null = null;
	/** Ce qui reste proposé : l'appelant l'écrit après un rattachement. */
	export let proposition: LotsAuNom | null = null;

	let erreur = '';
	let coches = new Set<number>();
	$: retenus = proposition ? coches : null;
	$: homonyme = proposition?.porteurs.some((p) => p.identique);

	onMount(() => {
		void lire();
		return apresListePerimee(lire);
	});

	async function lire() {
		const illisible = $t('Les lots à ce nom de famille n’ont pas pu être lus.');
		try {
			proposition = await arrivees.lotsDuNom(compteId);
			if (!proposition) erreur = illisible;
		} catch (e) {
			erreur = messageErreur(e, illisible);
		}
	}
</script>

{#if erreur}
	<p class="muted" role="status">{erreur}</p>
{:else if proposition}
	<LignesProposees
		lignes={proposition.lignes}
		bind:retenues={coches}
		intitule={$t('Lots à ce nom de famille')}
		phrase={homonyme
			? $t(
					'Une autre personne porte le même nom et le même prénom. Cochez les lots de celle dont voici le compte :',
				)
			: $t(
					'Le fichier du syndic met ces lots à ce nom de famille, sans nommer cette personne en entier. Cochez ceux qui sont à elle :',
				)}
	/>
	{#if proposition.lignes.length && proposition.porteurs.length}
		<div class="porteurs">
			<p>{$t('Portent aussi ce nom :')}</p>
			<ul>
				{#each proposition.porteurs as p, i (i)}
					<li>
						{p.nom_affiche}{SEPARATEUR.tiret}{p.lots.join(', ') || $t('Aucun lot')}
					</li>
				{/each}
			</ul>
		</div>
	{/if}
{/if}

<style>
	.porteurs {
		margin: 0.75rem 0;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.porteurs p {
		margin: 0;
	}
	.porteurs ul {
		margin: 0.25rem 0 0;
		padding-left: 1.25rem;
	}
</style>

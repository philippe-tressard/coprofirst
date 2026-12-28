<!--
  **Confier un badge du lot à une personne extérieure, ou le reprendre** (#3777) —
  depuis « Mes lots & accès », pour le copropriétaire du lot (conjoint compris).

  > « ajouter un aidant (infirmier, proche, caractérisant par sa fonction et son nom,
  >   voire tél ou email en optionnel) »

  Le geste n'est offert que si le serveur le dit (`peut_confier`, le prédicat que sa
  route lit) : un locataire qui tient un badge du lot ne le confie pas. Le formulaire
  s'ouvre dans la liste, sous la ligne du badge (`ux-patterns` §14 ter).
-->
<script lang="ts">
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import ChampsPersonneExterieure from '#lib/components/ChampsPersonneExterieure.svelte';
	import { acces as accesApi, type AccesPorteur } from '#lib/api/acces.ts';
	import { personneIncomplete, saisieDePersonne } from '#lib/personne-exterieure.ts';
	import { confirmerPuis } from '#lib/confirmation.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/** `vigik` ou `telecommande` — la clé du type, telle que la route la lit. */
	export let typeCle: string;
	export let item: AccesPorteur;
	/** `true` : le formulaire, sous la ligne du badge ; `false` : les boutons du geste. */
	export let formulaire = false;
	/** La liste n'ouvre qu'un formulaire à la fois : c'est elle qui le tient. */
	export let onOuvrir: () => void = () => {};
	export let onFermer: () => void = () => {};
	/** Après un geste réussi : la liste se relit. */
	export let onModifie: () => Promise<void>;

	let personne = saisieDePersonne(item.personne_exterieure);
	let enCours = false;

	async function enregistrer() {
		enCours = true;
		const fait = await tenter(async () => {
			await accesApi.remettrePersonneExterieure(typeCle, item.id, personne);
			await onModifie();
		}, $t('Badge confié'));
		enCours = false;
		if (fait) onFermer();
	}

	function reprendre() {
		confirmerPuis(
			$t('La personne extérieure a rendu le badge ? Sa fiche sera effacée.'),
			$t('Badge repris'),
			async () => {
				await accesApi.reprendrePersonneExterieure(typeCle, item.id);
				await onModifie();
			},
		);
	}
</script>

{#if formulaire}
	<div class="confier">
		<ChampsPersonneExterieure bind:personne prefixe="confier-{typeCle}-{item.id}" />
		<PiedFormulaire
			{enCours}
			desactive={personneIncomplete(personne)}
			soumission={false}
			petit
			on:annule={onFermer}
			on:enregistre={enregistrer}
		/>
	</div>
{:else}
	<button
		class="btn btn-sm btn-outline"
		title={$t('Noter la personne extérieure (aidant, proche) qui a cet accès')}
		on:click={onOuvrir}
	>
		{item.personne_exterieure && !item.personne_exterieure.masquee
			? $t('Modifier la personne')
			: $t('Confier')}
	</button>
	{#if item.personne_exterieure}
		<button
			class="btn btn-sm btn-outline"
			title={$t('La personne a rendu l’accès : sa fiche est effacée')}
			on:click={reprendre}
		>
			{$t('Reprendre')}
		</button>
	{/if}
{/if}

<style>
	.confier {
		padding: 0.5rem 0;
	}
</style>

<!--
  **Choisir un compte du site** par son nom (#4129) : la frappe filtre la liste reçue
  (`comptesDuSite`). Celui des acheteurs d'une vente, et de l'acheteur reconnu après coup ; celui
  d'une demande de badge, où la liste porte aussi des personnes sans compte.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import type { LigneRecherche } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ComptesTrouves from '#lib/components/ComptesTrouves.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { contientTousLesMots } from '#lib/texte.ts';

	export let id: string;
	export let comptes: LigneRecherche[];
	/** Ceux qui sont déjà pris. */
	export let exclus: (number | null)[] = [];
	/** Ce que la liste contient, quand ce ne sont pas les seuls comptes. */
	export let dans: string | undefined = undefined;
	export let aucun: string | undefined = undefined;

	/** Au-delà, préciser la recherche vaut mieux que dérouler la liste. */
	const RESULTATS_AFFICHES = 6;

	const dispatch = createEventDispatcher<{ choisir: LigneRecherche }>();
	let recherche = '';

	$: cherche = recherche.trim();
	$: trouves = cherche
		? comptes
				.filter((c) => !exclus.includes(c.id) && contientTousLesMots([c.titre], cherche))
				.slice(0, RESULTATS_AFFICHES)
		: [];

	//  Par rang : l'`id` d'une personne sans compte est celui d'un lot, il peut valoir un compte.
	function retenir(rang: number) {
		const compte = trouves[rang];
		if (!compte) return;
		recherche = '';
		dispatch('choisir', compte);
	}
</script>

<ChampRecherche
	{id}
	bind:valeur={recherche}
	placeholder={$t('Nom ou prénom…')}
	dans={dans ?? $t('comptes du site')}
/>
{#if trouves.length}
	<ComptesTrouves
		comptes={trouves.map((c, rang) => ({ id: rang, nom: c.titre, detail: c.sous_titre }))}
		on:choisir={(e) => retenir(e.detail)}
	/>
{:else if cherche}
	<p class="muted" role="status">{aucun ?? $t('Aucun compte trouvé')}</p>
{/if}

<style>
	p {
		font-size: var(--fs-sm);
		margin: 0.5rem 0;
	}
</style>

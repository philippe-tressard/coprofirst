<!--
  Ce qu'une personne a dit de son arrivée ou de son achat, lu par le CONSEIL (#4130) : à la
  validation de son compte et sur sa fiche. « Non précisé » se lit tel quel, et le conseil peut
  compléter. Se charge seul ; `arrivee` est liée pour que l'hôte propose la suite.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { arrivees, type ArriveeDuConseil } from '#lib/api/index.ts';
	import { arriveeAEnvoyer, saisieDepuis } from '#lib/arrivee-declaree.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import ChampsArrivee from './ChampsArrivee.svelte';
	import RecapArrivee from './RecapArrivee.svelte';

	export let compteId: number;
	export let statut: string;
	export let arrivee: ArriveeDuConseil | null = null;
	/** Faux pour un compte fermé : le serveur refuse d'y ajouter une réponse. */
	export let modifiable = true;

	let chargement = true;
	let erreur = '';
	let ouvert = false;
	let enCours = false;
	let saisie = saisieDepuis();

	onMount(async () => {
		try {
			arrivee = await arrivees.lire(compteId);
		} catch (e) {
			erreur = messageErreur(e, $t('Les réponses sur l’arrivée n’ont pas pu être lues.'));
		} finally {
			chargement = false;
		}
	});

	function completer() {
		saisie = saisieDepuis(arrivee);
		ouvert = true;
	}

	async function enregistrer() {
		enCours = true;
		const fait = await tenter(async () => {
			arrivee = await arrivees.completer(compteId, {
				...arriveeAEnvoyer(saisie, statut),
				version: arrivee?.version ?? '',
			});
		}, $t('Réponses enregistrées'));
		enCours = false;
		if (fait) ouvert = false;
	}
</script>

<EtatListe compact {chargement} {erreur} vide={false}>
	{#if arrivee && ouvert}
		<ChampsArrivee
			uid="arrivee-{compteId}"
			{statut}
			bind:saisie
			ancienInutile={arrivee.ancien_inutile}
			interphoneInutile={arrivee.interphone_inutile}
			parLeConseil
		/>
		<PiedFormulaire
			{enCours}
			soumission={false}
			on:annule={() => (ouvert = false)}
			on:enregistre={enregistrer}
		/>
	{:else if arrivee}
		<RecapArrivee {arrivee} {statut} avecVides />
		{#if modifiable}
			<button type="button" class="btn btn-xs btn-outline completer" on:click={completer}>
				{$t('Compléter')}
			</button>
		{/if}
	{/if}
</EtatListe>

<style>
	.completer {
		margin-top: 0.6rem;
	}
</style>

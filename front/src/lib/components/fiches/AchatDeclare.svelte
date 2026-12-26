<!--
  Ce que l'acheteur a déclaré de son achat (#4130), au-dessus de la saisie d'une vente : le
  conseil le compare au lot, et le compte et la date sont déjà repris. Une date à venir ne l'est
  pas : la vente s'enregistre quand elle a eu lieu.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { arrivees, fiches, type ArriveeDuConseil } from '#lib/api/index.ts';
	import RecapArrivee from '#lib/components/arrivee/RecapArrivee.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { jourIso } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { acheteurVide, type AcheteurEnSaisie } from '#lib/vente.ts';

	export let compteId: number;
	export let acheteurs: AcheteurEnSaisie[];
	export let dateVente: string;

	let arrivee: ArriveeDuConseil | null = null;
	let statut = '';
	let erreur = '';

	onMount(async () => {
		try {
			const [dite, { compte }] = await Promise.all([
				arrivees.lire(compteId),
				fiches.personne(compteId),
			]);
			acheteurs = [
				{
					...acheteurVide(0),
					compteId,
					compteNom: compte.nom_affiche,
					compteDetail: compte.statut_libelle,
				},
			];
			if (dite.date_arrivee) dateVente = dite.date_arrivee <= jourIso() ? dite.date_arrivee : '';
			statut = compte.statut;
			arrivee = dite;
		} catch (e) {
			erreur = messageErreur(e, $t('Les réponses sur l’arrivée n’ont pas pu être lues.'));
		}
	});
</script>

<EtatListe compact {erreur} />
{#if arrivee?.renseignee}
	<div class="declare">
		<p>{$t('Déclaré par l’acheteur, à vérifier :')}</p>
		<RecapArrivee {arrivee} {statut} avecVides />
	</div>
{/if}

<style>
	.declare {
		margin-bottom: 0.75rem;
		font-size: var(--fs-sm);
	}
	.declare p {
		margin: 0 0 0.4rem;
		font-weight: 600;
	}
</style>

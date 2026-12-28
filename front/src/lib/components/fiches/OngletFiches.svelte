<!--
  Espace CS › **Fiches** (#3780) : la recherche à filtres combinés, puis la fiche complète
  d'une personne, inscrite ou non, ou d'un lot. Réservé au conseil syndical et à l'administrateur — c'est la
  route qui refuse (`require_cs_or_admin`), l'onglet ne fait que ne pas s'offrir.

  L'adresse dit ce qu'on lit : sans paramètre, la recherche ; `?personne=12`, `?lot=34`
  ou `?sans-compte=…`, la fiche (`#lib/fiches`). Une fiche se copie donc, et « Précédent » ramène à la recherche
  telle qu'on l'avait laissée. Aucune consultation n'est journalisée (arbitré le 20/12/2026).

  La fiche est CHARGÉE ici, une fois pour les trois types ; `FichePersonne`,
  `FicheSansCompte` et `FicheLot` ne font que la rendre ; une vente enregistrée ou des lots
  rattachés la relisent.
-->
<script lang="ts">
	import {
		fiches,
		type FicheLot as DonneesLot,
		type FichePersonne as DonneesPersonne,
		type FicheSansCompte as DonneesSansCompte,
	} from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { messageErreur, relireApresEcriture } from '#lib/erreurs.ts';
	import { ficheDemandee, versRecherche, type FicheDesignee } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import FicheLot from './FicheLot.svelte';
	import FichePersonne from './FichePersonne.svelte';
	import FicheSansCompte from './FicheSansCompte.svelte';
	import RechercheFiches from './RechercheFiches.svelte';

	type Lue =
		| { type: 'personne'; donnees: DonneesPersonne }
		| { type: 'sans-compte'; donnees: DonneesSansCompte }
		| { type: 'lot'; donnees: DonneesLot };

	async function lire(d: FicheDesignee): Promise<Lue> {
		if (d.type === 'sans-compte') return { type: d.type, donnees: await fiches.sansCompte(d.id) };
		return d.type === 'personne'
			? { type: d.type, donnees: await fiches.personne(d.id) }
			: { type: d.type, donnees: await fiches.lot(d.id) };
	}

	$: demandee = ficheDemandee($lieu.url.searchParams);
	$: cle = demandee ? JSON.stringify(demandee) : '';

	let lue: Lue | null = null;
	let chargement = false;
	let erreur = '';
	let tour = 0;

	async function charger(designee: FicheDesignee) {
		//  D'une fiche à l'autre par un lien : seule la dernière demandée s'affiche.
		const rang = ++tour;
		chargement = true;
		erreur = '';
		lue = null;
		try {
			const recue = await lire(designee);
			if (rang === tour) lue = recue;
		} catch (e) {
			if (rang === tour) erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			if (rang === tour) chargement = false;
		}
	}
	/** Après un geste sur la fiche : la relire sans la fermer. */
	async function relire(designee: FicheDesignee) {
		const rang = ++tour;
		const recue = await lire(designee);
		if (rang === tour) lue = recue;
	}
	const relireLaFiche = () => relireApresEcriture(() => relire(JSON.parse(cle) as FicheDesignee));
	//  `cle` seule relance : un filtre qui change dans l'adresse ne recharge pas la fiche.
	$: if (cle) charger(JSON.parse(cle) as FicheDesignee);
</script>

{#if !demandee}
	<RechercheFiches />
{:else}
	<a class="retour" href={versRecherche($lieu.url)}>‹ {$t('Retour à la recherche')}</a>
	<EtatListe {chargement} {erreur} vide={false} titreErreur={$t('Impossible d’afficher la fiche')}>
		{#if lue?.type === 'personne'}
			<FichePersonne fiche={lue.donnees} onChange={relireLaFiche} />
		{:else if lue?.type === 'sans-compte'}
			<FicheSansCompte fiche={lue.donnees} />
		{:else if lue?.type === 'lot'}
			<FicheLot fiche={lue.donnees} on:change={relireLaFiche} />
		{/if}
	</EtatListe>
{/if}

<style>
	.retour {
		display: inline-block;
		padding: 0.5rem 0;
		font-size: var(--fs-sm);
		color: var(--color-primary);
	}
</style>

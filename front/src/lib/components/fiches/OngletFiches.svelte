<!--
  Espace CS › **Fiches** (#3780) : la recherche à filtres combinés, puis la fiche complète
  d'une personne ou d'un lot. Réservé au conseil syndical et à l'administrateur — c'est la
  route qui refuse (`require_cs_or_admin`), l'onglet ne fait que ne pas s'offrir.

  L'adresse dit ce qu'on lit : sans paramètre, la recherche ; `?personne=12` ou `?lot=34`,
  la fiche (`#lib/fiches`). Une fiche se copie donc, et « Précédent » ramène à la recherche
  telle qu'on l'avait laissée. Aucune consultation n'est journalisée (arbitré le 20/12/2026).

  La fiche est CHARGÉE ici, une fois pour les deux types ; `FichePersonne` et `FicheLot`
  ne font que la rendre.
-->
<script lang="ts">
	import {
		fiches,
		type FicheLot as DonneesLot,
		type FichePersonne as DonneesPersonne,
	} from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { ficheDemandee, versRecherche, type TypeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import FicheLot from './FicheLot.svelte';
	import FichePersonne from './FichePersonne.svelte';
	import RechercheFiches from './RechercheFiches.svelte';

	type Lue = { type: 'personne'; donnees: DonneesPersonne } | { type: 'lot'; donnees: DonneesLot };

	$: demandee = ficheDemandee($lieu.url.searchParams);
	$: cle = demandee ? `${demandee.type}-${demandee.id}` : '';

	let lue: Lue | null = null;
	let chargement = false;
	let erreur = '';
	let tour = 0;

	async function charger(type: TypeFiche, id: number) {
		//  D'une fiche à l'autre par un lien : seule la dernière demandée s'affiche.
		const rang = ++tour;
		chargement = true;
		erreur = '';
		lue = null;
		try {
			const recue: Lue =
				type === 'personne'
					? { type, donnees: await fiches.personne(id) }
					: { type, donnees: await fiches.lot(id) };
			if (rang === tour) lue = recue;
		} catch (e) {
			if (rang === tour) erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			if (rang === tour) chargement = false;
		}
	}
	//  `cle` seule relance : un filtre qui change dans l'adresse ne recharge pas la fiche.
	$: if (cle) {
		const [type, id] = cle.split('-');
		charger(type as TypeFiche, Number(id));
	}
</script>

{#if !demandee}
	<RechercheFiches />
{:else}
	<a class="retour" href={versRecherche($lieu.url)}>‹ {$t('Retour à la recherche')}</a>
	<EtatListe {chargement} {erreur} vide={false} titreErreur={$t('Impossible d’afficher la fiche')}>
		{#if lue?.type === 'personne'}
			<FichePersonne fiche={lue.donnees} />
		{:else if lue?.type === 'lot'}
			<FicheLot fiche={lue.donnees} />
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

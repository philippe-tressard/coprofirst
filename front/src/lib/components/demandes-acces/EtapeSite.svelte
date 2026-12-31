<!--
  La même chose là où le badge se programme (#4370) : Intratone, ou le lecteur du bâtiment.
  Hostachy n'y a pas accès : il donne de quoi le recopier, et retient que c'est fait.
-->
<script lang="ts">
	import type { DemandeDetail } from '#lib/api/index.ts';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { t, tn } from '#lib/i18n/index.ts';
	import FicheLignes from './FicheLignes.svelte';
	import LienSite from './LienSite.svelte';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let onValider: () => void;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;
</script>

<GesteEnPlace
	question={demande.type === 'vigik'
		? $tn(
				'Programmez ce Vigik pour le bâtiment, au nom du demandeur.',
				'Programmez ces Vigik pour le bâtiment, au nom du demandeur.',
				demande.codes.length,
			)
		: demande.site
			? $tn(
					'Dans {site}, passez cette télécommande de « STOCK » au nom du demandeur.',
					'Dans {site}, passez ces télécommandes de « STOCK » au nom du demandeur.',
					demande.codes.length,
					{ site: demande.site },
				)
			: $tn(
					'Sur le site des télécommandes, passez celle-ci de « STOCK » au nom du demandeur.',
					'Sur le site des télécommandes, passez celles-ci de « STOCK » au nom du demandeur.',
					demande.codes.length,
				)}
	libelle={demande.site
		? $t('C’est fait dans {site}', { site: demande.site })
		: demande.type === 'vigik'
			? $t('Le Vigik est programmé')
			: $t('C’est fait')}
	{enCours}
	{onAnnuler}
	{libelleAnnuler}
	{onValider}
>
	<LienSite {demande} />
	<FicheLignes
		copiable
		lignes={[
			[$t('Nom'), demande.demandeur_nom],
			[$t('Lot'), demande.lot],
			[$t('Code'), demande.codes.join(', ')],
			[$t('Ouvre'), demande.ouvre],
		]}
	/>
</GesteEnPlace>

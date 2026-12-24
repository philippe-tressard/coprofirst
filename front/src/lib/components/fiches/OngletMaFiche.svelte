<!--
  « Mes lots & accès » › **Ma fiche** (#4026) : la fiche que le conseil lit d'une personne,
  lue par elle-même, et son PDF. L'adresse ne désigne personne : le serveur rend celle de la
  session (`GET /ma-fiche`), sans ce que le conseil se dit ni les coordonnées des autres
  (`routers/admin/fiches_soi_schemas`).

  Même rendu que la fiche du conseil (`FichePersonne`) ; ses écarts : arbitrage n° 111.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { fiches, type MaFiche } from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import FichePersonne from './FichePersonne.svelte';

	let fiche: MaFiche | null = null;
	let erreur = '';

	onMount(async () => {
		try {
			fiche = await fiches.maFiche();
		} catch (e) {
			erreur = messageErreur(e, $t('Chargement impossible'));
		}
	});
</script>

<EtatListe
	chargement={!fiche && !erreur}
	{erreur}
	vide={false}
	titreErreur={$t('Impossible d’afficher votre fiche')}
>
	{#if fiche}<FichePersonne {fiche} />{/if}
</EtatListe>

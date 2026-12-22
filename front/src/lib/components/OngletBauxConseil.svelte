<!--
  **Espace CS › Baux** (#3918) : tous les baux de la résidence, et l'arrivant que le
  conseil enregistre. Né de Mes lots & accès, où le conseil les tenait parmi ses
  propres lots — l'écran d'une personne, pour un travail de la copropriété.

  L'écran est celui du bailleur (`OngletGestionLocative`), en mode `conseil` : les
  routes du conseil (`gestesBail`), les lots de la résidence, la suppression.
-->
<script lang="ts">
	import OngletGestionLocative from '#lib/components/OngletGestionLocative.svelte';
	import GestesBail from '#lib/components/GestesBail.svelte';
	import { bailleur as bailApi, type Bail } from '#lib/api/index.ts';
	import { bailEnCours } from '#lib/bail.ts';
	import { quandAuthResolue } from '#lib/stores/auth.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { t } from '#lib/i18n/index.ts';

	/**  Le sous-onglet de l'adresse : « actif » ou « archives ». */
	export let bailTab = 'actif';
	/**  La création, ouverte depuis l'en-tête de l'Espace CS. */
	export let showNewBail = false;

	let baux: Bail[] = [];
	let bauxLoading = true;
	let newBailLotIds = new Set<number>();
	let bailEdite: Bail | null = null;
	let bailAcces: Bail | null = null;

	$: bauxActifs = baux.filter(bailEnCours);
	$: bauxTermines = baux.filter((b) => b.statut === 'termine');

	const lireBaux = () => bailApi.bauxDuConseil();

	quandAuthResolue(async () => {
		try {
			baux = await lireBaux();
		} catch (e) {
			toast('error', messageErreur(e, $t('Erreur de chargement des baux')));
		} finally {
			bauxLoading = false;
		}
	});
</script>

<OngletGestionLocative
	conseil
	bind:baux
	{bauxActifs}
	{bauxTermines}
	{bauxLoading}
	{bailTab}
	bind:showNewBail
	bind:newBailLotIds
	ouvrirEditionLocataire={(bail) => (bailEdite = bail)}
	ouvrirAccesBail={(bail) => (bailAcces = bail)}
	{lireBaux}
/>
<GestesBail conseil bind:baux bind:bailEdite bind:bailAcces />

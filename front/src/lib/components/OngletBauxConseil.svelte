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
	import { arrivees, bailleur as bailApi, fiches, type Bail } from '#lib/api/index.ts';
	import { bauxParEtat, type ArrivantDeclare } from '#lib/bail.ts';
	import { entierDe } from '#lib/fiches.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { retirerDeLAdresse } from '#lib/parametres-adresse.ts';
	import { quandAuthResolue } from '#lib/stores/auth.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Le sous-onglet de l'adresse : « actif » ou « archives ». */
	export let bailTab = 'actif';
	/**  La création, ouverte depuis l'en-tête de l'Espace CS. */
	export let showNewBail = false;

	let baux: Bail[] = [];
	let bauxLoading = true;
	let bauxErreur = '';
	let newBailLotIds = new Set<number>();
	let bailEdite: Bail | null = null;
	let bailAcces: Bail | null = null;
	/** Le locataire qui a déclaré son arrivée (#4130), depuis sa fiche : `?locataire=34&lot=12`. */
	let declare: ArrivantDeclare | null = null;
	let repris = false;
	//  Enregistré ou annulé : recharger la page ne rouvre pas la même saisie.
	$: if (repris && !declare) {
		repris = false;
		retirerDeLAdresse('locataire', 'lot');
	}

	$: ({ actifs: bauxActifs, termines: bauxTermines } = bauxParEtat(baux));

	const lireBaux = () => bailApi.bauxDuConseil();

	quandAuthResolue(async () => {
		try {
			baux = await lireBaux();
		} catch (e) {
			bauxErreur = messageErreur(e, $t('Erreur de chargement des baux'));
		} finally {
			bauxLoading = false;
		}
		const id = entierDe($lieu.url.searchParams, 'locataire');
		if (id) await reprendre(id, entierDe($lieu.url.searchParams, 'lot'));
	});

	const reprendre = (id: number, lotId: number | null) =>
		tenter(async () => {
			const [dite, { compte }] = await Promise.all([arrivees.lire(id), fiches.personne(id)]);
			declare = {
				compte: { ...compte, email_masque: compte.email },
				dateEntree: dite.date_arrivee ?? '',
				lotId,
			};
			repris = true;
		});
</script>

<OngletGestionLocative
	conseil
	bind:baux
	{bauxActifs}
	{bauxTermines}
	{bauxLoading}
	{bauxErreur}
	{bailTab}
	bind:showNewBail
	bind:newBailLotIds
	bind:declare
	ouvrirEditionLocataire={(bail) => (bailEdite = bail)}
	ouvrirAccesBail={(bail) => (bailAcces = bail)}
	{lireBaux}
/>
<GestesBail conseil bind:baux bind:bailEdite bind:bailAcces />

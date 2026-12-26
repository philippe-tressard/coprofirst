<!--
  **Les deux gestes qu'on ouvre sur un bail** : corriger son locataire, gérer ses
  accès. Écrits une fois pour les deux écrans qui listent des baux (#3918) — Mes
  lots & accès, où la vue bailleur les ouvre aussi depuis l'onglet des lots, et
  l'onglet « Baux » de l'Espace CS.

  L'écran hôte ne tient que la DÉSIGNATION (`bailEdite`, `bailAcces`) : la saisie
  de la correction naît ici, à l'ouverture, et meurt à la fermeture.
-->
<script lang="ts">
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	//  Statique : l'écran de baux l'a déjà (`OngletGestionLocative`), et Mes lots
	//  diffère ce composant entier, chargé au premier geste.
	import FormulaireBail from '#lib/components/FormulaireBail.svelte';
	import { tenter } from '#lib/erreurs.ts';
	import {
		bauxDeLaPersonne,
		champsLocataire,
		coordonnees,
		gestesBail,
		nomLocataire,
	} from '#lib/bail.ts';
	import type { Bail, MonLot } from '#lib/api/index.ts';
	import { accesDuBailleur, accesDuConseil } from '#lib/acces-bail.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Les baux affichés — LIÉS : une correction s'y reporte. */
	export let baux: Bail[] = [];
	/**  L'Espace CS (routes du conseil) ou Mes lots (routes du bailleur). */
	export let conseil = false;
	/**  Les lots de qui regarde : le type d'un lot dit quels accès il admet. */
	export let lots: MonLot[] = [];
	export let bailEdite: Bail | null = null;
	export let bailAcces: Bail | null = null;

	let editLocataire = champsLocataire();
	let editLocataireId: number | null = null;
	let edite: number | null = null;
	//  Préremplie à l'ouverture, une fois par bail : la saisie ne se réécrit pas sous les doigts.
	$: if (bailEdite && bailEdite.id !== edite) {
		edite = bailEdite.id;
		editLocataire = champsLocataire(bailEdite);
		editLocataireId = bailEdite.locataire_id ?? null;
	} else if (!bailEdite) edite = null;

	$: typeLot = bailAcces ? (lots.find((l) => l.id === bailAcces?.lot_id)?.type ?? null) : null;

	async function sauvegarderLocataire() {
		if (!bailEdite) return;
		const cible = bailEdite;
		await tenter(async () => {
			const corriger = gestesBail(conseil).corriger;
			const updated = await corriger(cible.id, {
				...editLocataire,
				date_entree: editLocataire.date_entree || null,
				date_sortie_prevue: editLocataire.date_sortie_prevue || null,
				locataire_id: editLocataireId ?? null,
			});
			//  Le crayon est celui de la PERSONNE, en tête de son bloc (`parPersonne`) : ses
			//  autres baux en cours reçoivent le même locataire, sinon corriger un nom
			//  scinderait le bloc — jamais ceux d'un homonyme (`bauxDeLaPersonne`). Le reste
			//  (sortie prévue, notes) est propre à chaque bail.
			const personne = { locataire_id: editLocataireId ?? null, ...coordonnees(editLocataire) };
			const freres = bauxDeLaPersonne(baux, cible);
			//  Une entrée inconnue se complète aussi sur eux, qui n'ont pas de crayon (#3956) ;
			//  une date déjà connue ne bouge pas.
			const entree = editLocataire.date_entree;
			const charge = (b: Bail) =>
				entree && b.date_entree_connue === false ? { ...personne, date_entree: entree } : personne;
			const relus = [updated, ...(await Promise.all(freres.map((b) => corriger(b.id, charge(b)))))];
			baux = baux.map((b) => {
				const relu = relus.find((r) => r.id === b.id);
				return relu ? { ...relu, objets: b.objets } : b;
			});
			bailEdite = null;
		}, $t('Informations mises à jour'));
	}
</script>

<!--  Enveloppé pour sa `cle` : le formulaire est rendu en bas de page
      (`FormulaireCreation` le fait venir sous les yeux). -->
{#if bailEdite}
	<FormulaireCreation titre={$t('Modifier les informations')} cle={bailEdite.id}>
		<!--  Un formulaire NEUF par bail : la recherche de compte garde un état, qui ne
		      doit pas passer d'un bail à l'autre. -->
		{#key bailEdite.id}
			<FormulaireBail
				edition
				intitule=""
				bind:bail={editLocataire}
				bind:locataireId={editLocataireId}
				on:annuler={() => (bailEdite = null)}
				on:enregistrer={sauvegarderLocataire}
			/>
		{/key}
	</FormulaireCreation>
{/if}

{#if bailAcces}
	<!--  Le bail fixé ici : le rétrécissement de `{#if}` ne traverse pas le snippet. -->
	{@const bail = bailAcces}
	<ChargementDiffere charger={() => import('#lib/components/ModaleAccesBail.svelte')}>
		{#snippet contenu(ModaleAccesBail)}
			<ModaleAccesBail
				{bail}
				titre={$t('Accès — {nom}', { nom: nomLocataire(bail, $t) })}
				{typeLot}
				client={conseil ? accesDuConseil : accesDuBailleur}
				lectureSeule={conseil && !bail.acces_par_le_conseil}
				on:fermer={() => {
					bailAcces = null;
					//  Une liste neuve : l'écran hôte relit les badges montrés sous chaque bail.
					baux = [...baux];
				}}
			/>
		{/snippet}
	</ChargementDiffere>
{/if}

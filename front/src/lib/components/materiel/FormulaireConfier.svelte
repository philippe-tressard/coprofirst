<!--
  **Confier** une clé ou un matériel (#4362) : à un compte, à une entreprise du carnet, ou à
  une personne sans compte — le jardinier du dimanche, le proche qui rend service.

  Les listes se lisent à l'ouverture de ce formulaire, jamais à celle de l'onglet : prendre et
  rendre, les gestes de tous les jours, n'en ont pas besoin. Les comptes fermés et les
  prestataires archivés n'y sont pas : le serveur les refuse.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import type { Detention, ObjetCommun, RemiseObjet } from '#lib/api/index.ts';
	import ChampsPersonneExterieure from '#lib/components/ChampsPersonneExterieure.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { DETENTEURS_OBJET, retourPropose } from '#lib/materiel.ts';
	import { personneIncomplete, personneVierge } from '#lib/personne-exterieure.ts';
	import { chargerDetenteurs, type Detenteurs } from '#lib/propositions-acces.ts';
	import ChampRetour from './ChampRetour.svelte';

	export let objet: ObjetCommun;
	/** L'exemplaire qui passe de main en main ; sans lui, un de ceux qui sont à leur place. */
	export let de: Detention | null = null;
	export let enCours = false;
	export let onAnnuler: () => void;
	export let onConfier: (remise: RemiseObjet) => void;

	const id = `confier-${objet.id}`;

	let listes: Detenteurs | null = null;
	let erreur = '';
	let genre: string = DETENTEURS_OBJET[0].val;
	let compteId: number | null = null;
	let prestataireId: number | null = null;
	let personne = personneVierge();
	let jour = retourPropose();
	let permanent = false;

	onMount(async () => {
		try {
			listes = await chargerDetenteurs();
		} catch (e) {
			erreur = messageErreur(e);
		}
	});

	$: ({ repere } = objet);
	$: incomplet =
		(genre === 'compte'
			? !compteId
			: genre === 'prestataire'
				? !prestataireId
				: personneIncomplete(personne)) ||
		(!permanent && !jour);

	const confier = () =>
		onConfier({
			utilisateur_id: genre === 'compte' ? compteId : null,
			prestataire_id: genre === 'prestataire' ? prestataireId : null,
			personne_exterieure: genre === 'exterieur' ? personne : null,
			detention_id: de?.id ?? null,
			retour_prevu: permanent ? null : jour,
			sans_retour: permanent,
		});
</script>

<GesteEnPlace
	question={de
		? $t('{repere} passe de {nom} à quelqu’un d’autre.', { repere })
		: $t('Un exemplaire de {repere} quitte sa place.', { repere })}
	gras={de ? { nom: de.nom } : {}}
	libelle={$t('Confier')}
	{enCours}
	desactive={incomplet}
	{onAnnuler}
	onValider={confier}
>
	{#if !listes}
		<EtatListe chargement={!erreur} {erreur} titreErreur={$t('Impossible d’afficher les listes')} />
	{:else}
		<ChoixPastilles
			options={DETENTEURS_OBJET.map((o) => ({ ...o, label: $t(o.label) }))}
			bind:valeur={genre}
			tous={false}
			libelle={$t('À qui')}
		/>
		{#if genre === 'compte'}
			<label class="field">
				<span>{$t('Compte')}<EtoileRequis vide={!compteId} /></span>
				<select bind:value={compteId}>
					<option value={null}>{$t('— choisir une personne —')}</option>
					{#each listes.porteurs.filter((p) => p.actif) as p (p.id)}
						<option value={p.id}>{p.affiche}</option>
					{/each}
				</select>
				<span class="aide">
					{$t('La personne est prévenue dans l’application, sans détail sur ce qui est confié.')}
				</span>
			</label>
		{:else if genre === 'prestataire'}
			<label class="field">
				<span>{$t('Prestataire')}<EtoileRequis vide={!prestataireId} /></span>
				<select bind:value={prestataireId}>
					<option value={null}>{$t('— choisir un prestataire —')}</option>
					{#each listes.prestataires.filter((p) => !p.archivee) as p (p.id)}
						<option value={p.id}>{p.nom}</option>
					{/each}
				</select>
			</label>
		{:else}
			<ChampsPersonneExterieure
				bind:personne
				prefixe={id}
				aide={$t(
					'Lu par le conseil syndical et l’administration seulement. Le téléphone et le courriel s’effacent au retour ; le nom, 12 mois après, ou 3 ans pour la dernière personne à l’avoir eu.',
				)}
			/>
		{/if}
		<ChampRetour {id} bind:jour bind:permanent />
	{/if}
</GesteEnPlace>

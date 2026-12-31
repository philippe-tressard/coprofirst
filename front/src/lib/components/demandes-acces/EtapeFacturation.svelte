<!--
  Envoyer la facturation (#4370) : le courriel au syndic, et le récapitulatif au demandeur et à
  son bailleur. Les deux se lisent avant de partir ; la demande est alors terminée.
-->
<script lang="ts">
	import {
		demandesAcces,
		type ApercuDiffusion as ApercuEnvoi,
		type DemandeDetail,
	} from '#lib/api/index.ts';
	import ApercuDiffusion from '#lib/components/ApercuDiffusion.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { ceQuIlApprend, centimesDepuis, eurosDepuis } from '#lib/demandes-acces.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let demande: DemandeDetail;
	export let enCours = false;
	/** Rend `true` quand la demande est close : la fenêtre se ferme alors. */
	export let onValider: (montantCentimes: number | null, sansEnvoi: boolean) => Promise<boolean>;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;
	/** La date ou le lieu se corrigent tant que rien n'est parti. */
	export let onCorrigerLaRemise: () => void;

	let euros = eurosDepuis(demande.montant_centimes ?? demande.montant_propose_centimes);
	let apercu: ApercuEnvoi | null = null;
	let chargement = false;
	let ouverte = false;

	$: centimes = centimesDepuis(euros);
	$: sansEnvoi = !!demande.envoi_impossible;
	/** Ni le syndic ni personne d'autre ne reçoit rien : il n'y a pas d'envoi à relire. */
	$: rienNePart = sansEnvoi && !demande.recap_a.length;
	$: incomplet = !sansEnvoi && centimes === null;

	async function lire() {
		ouverte = true;
		chargement = true;
		apercu = null;
		const lu = await tenter(async () => {
			const canaux = await Promise.all([
				...(centimes === null || sansEnvoi
					? []
					: [demandesAcces.apercuFacturation(demande.id, centimes)]),
				...(demande.recap_a.length ? [demandesAcces.apercuRecap(demande.id, centimes)] : []),
			]);
			apercu = { canaux, attribues_a_la_creation: [] };
		});
		chargement = false;
		if (!lu) ouverte = false;
	}

	async function envoyer() {
		if (await onValider(centimes, sansEnvoi)) ouverte = false;
	}
</script>

<GesteEnPlace
	libelle={rienNePart
		? $t('Terminer la demande')
		: sansEnvoi
			? $t('Relire et terminer')
			: $t('Relire et envoyer au syndic')}
	{enCours}
	desactive={incomplet}
	{onAnnuler}
	{libelleAnnuler}
	onValider={rienNePart ? envoyer : lire}
>
	{#if demande.envoi_impossible}
		<EncartAvertissement role="note">
			<strong>{$t('Le courriel au syndic ne peut pas partir.')}</strong>
			{demande.envoi_impossible}
			{$t('Transmettez-lui la facturation vous-même : la demande peut se terminer.')}
		</EncartAvertissement>
	{/if}
	<label class="field champ-court">
		<span>
			{$t('Montant (€)')}{#if !sansEnvoi}<EtoileRequis vide={centimes === null} />{/if}
		</span>
		<input type="number" min="0" step="0.01" inputmode="decimal" bind:value={euros} />
		{#if demande.montant_propose_centimes === null}
			<span class="aide">
				{$t('Le prix d’un badge se règle dans Admin › Badges et télécommandes.')}
			</span>
		{/if}
	</label>
	<p class="aide">
		{demande.locataire && demande.proprietaire_nom
			? $t('Le syndic facture {nom}, propriétaire du lot.', { nom: demande.proprietaire_nom })
			: $t('Le syndic facture le propriétaire du lot.')}
		{#if demande.recap_a.length}
			{$t('Récapitulatif envoyé à : {noms}.', { noms: demande.recap_a.join(', ') })}
		{/if}
		{ceQuIlApprend(demande, '', $t)}
	</p>
	<p>
		<button type="button" class="btn btn-outline btn-sm" on:click={onCorrigerLaRemise}>
			{$t('Corriger la remise')}
		</button>
	</p>
</GesteEnPlace>

{#if ouverte}
	<ApercuDiffusion
		{apercu}
		{chargement}
		envoi={enCours}
		libelleRetour={$t('Retour à la demande')}
		libelleSansEnvoi={$t('Terminer la demande')}
		on:envoyer={envoyer}
		on:retour={() => (ouverte = false)}
		on:annuler={() => (ouverte = false)}
	/>
{/if}

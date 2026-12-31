<!--
  Une demande de badge, ouverte (#4370) : ce que le demandeur a écrit, ce qu'il a déjà, les
  étapes, et le commentaire du conseil. Chaque geste rend la demande à jour ; refusé — un autre
  membre du conseil est passé avant —, elle se relit.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { demandesAcces, type DemandeDetail } from '#lib/api/index.ts';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { confirmerPuis, SUPPRESSION } from '#lib/confirmation.ts';
	import { fmtDate } from '#lib/date.ts';
	import { ceQuIlApprend, COMMENTAIRE_DEMANDE_MAX } from '#lib/demandes-acces.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { isAdmin } from '#lib/stores/auth.ts';
	import { fmtMontant } from '#lib/utils.ts';
	import BadgesDuDemandeur from './BadgesDuDemandeur.svelte';
	import CommentaireConseil from './CommentaireConseil.svelte';
	import EtapesDemande from './EtapesDemande.svelte';

	export let demandeId: number;
	/** La demande telle qu'elle vient d'être rendue : la liste et le registre la suivent. */
	export let onChange: (maj: DemandeDetail) => void;
	/** Supprimée : elle quitte la liste. */
	export let onSupprimee: () => void;
	export let onPlusTard: () => void;
	export let onAjouterAuStock: () => void;
	/** Avance à chaque mouvement du stock fait ailleurs : les codes libres se relisent. */
	export let revision = 0;

	let demande: DemandeDetail | null = null;
	let erreur = '';
	let enCours = false;
	let refus = false;
	let motif = '';

	async function lire() {
		erreur = '';
		try {
			demande = await demandesAcces.get(demandeId);
		} catch (e) {
			erreur = messageErreur(e);
		}
	}
	onMount(lire);
	let vue = revision;
	$: if (revision !== vue) suivre(revision);
	function suivre(r: number) {
		vue = r;
		void lire();
	}

	async function faire(action: () => Promise<DemandeDetail>, annonce: string): Promise<boolean> {
		if (enCours) return false;
		enCours = true;
		const fait = await tenter(async () => {
			demande = await action();
			onChange(demande);
		}, annonce);
		if (!fait && navigator.onLine) await lire();
		enCours = false;
		return fait;
	}

	async function refuser() {
		const fait = await faire(
			() => demandesAcces.refuser(demandeId, motif.trim() || null),
			$t('Demande refusée'),
		);
		if (fait) refus = false;
	}

	/** La personne n'a pas de compte à supprimer : sa demande est tout ce qui la nomme ici. */
	async function supprimer() {
		if (enCours || !demande) return;
		const quoi = $t(
			'La demande de {nom} sera effacée avec son nom et ses commentaires. À faire si cette personne demande l’effacement de ses données ; un badge déjà remis reste au lot.',
			{ nom: demande.demandeur_nom },
		);
		//  Au clic sur « Supprimer » seulement : tant qu'on lit la question, rien ne s'enregistre.
		const fait = await confirmerPuis(SUPPRESSION(quoi), $t('Demande supprimée'), async () => {
			enCours = true;
			try {
				await demandesAcces.supprimer(demandeId);
				onSupprimee();
			} finally {
				enCours = false;
			}
		});
		//  Refusée : un collègue vient peut-être de poser le badge.
		if (!fait && navigator.onLine) await lire();
	}
</script>

{#if !demande}
	<EtatListe chargement={!erreur} {erreur} titreErreur={$t('Impossible d’afficher la demande')} />
{:else}
	{#if demande.saisie_le}
		<p class="text-muted-sm">
			{demande.saisie_par
				? $t('Saisie par {nom} le {date}, au nom du demandeur.', {
						nom: demande.saisie_par,
						date: fmtDate(demande.saisie_le),
					})
				: $t('Saisie par le conseil le {date}, au nom du demandeur.', {
						date: fmtDate(demande.saisie_le),
					})}
		</p>
	{/if}
	{#if demande.commentaire}
		<p class="text-muted-sm titre-commentaire">{$t('Commentaire du demandeur')}</p>
		<p class="commentaire">{demande.commentaire}</p>
	{/if}
	<CommentaireConseil {demande} {enCours} {faire} />
	<BadgesDuDemandeur {demande} {enCours} {faire} />

	{#if demande.statut === 'refusee'}
		<EncartAvertissement role="note">
			<strong>{$t('Demande refusée le {date}.', { date: fmtDate(demande.traite_le) })}</strong>
			{demande.motif_refus ?? ''}
		</EncartAvertissement>
	{:else}
		<EtapesDemande {demande} {enCours} {faire} {onPlusTard} {onAjouterAuStock} />
		{#if demande.statut === 'acceptee'}
			<p class="fin" role="status">{$t('Demande terminée.')}</p>
			<p class="text-muted-sm facture">
				{#if demande.montant_centimes !== null}
					{$t('Facturé : {montant}.', { montant: fmtMontant(demande.montant_centimes / 100) })}
				{/if}
			</p>
		{:else if refus}
			<GesteEnPlace
				question={$t('Refuser la demande de {nom} ?')}
				gras={{ nom: demande.demandeur_nom }}
				libelle={$t('Refuser la demande')}
				danger
				{enCours}
				onAnnuler={() => (refus = false)}
				onValider={refuser}
			>
				<label class="field">
					{$t('Motif')}
					<textarea rows="2" bind:value={motif} maxlength={COMMENTAIRE_DEMANDE_MAX}></textarea>
					<span class="aide">{ceQuIlApprend(demande, $t('Envoyé au demandeur.'), $t)}</span>
				</label>
			</GesteEnPlace>
		{:else if demande.peut_refuser}
			<button type="button" class="btn btn-outline btn-sm" on:click={() => (refus = true)}>
				{$t('Refuser la demande')}
			</button>
		{/if}
	{/if}
	{#if $isAdmin && demande.peut_effacer && !refus}
		<div class="effacement">
			<button type="button" class="btn btn-outline btn-sm" disabled={enCours} on:click={supprimer}>
				{$t('Supprimer la demande')}
			</button>
		</div>
	{/if}
{/if}

<style>
	.titre-commentaire,
	.commentaire {
		margin: 0;
	}
	.fin {
		margin: 0;
		font-weight: 600;
	}
	.facture {
		margin: 0;
	}
	.effacement {
		margin-top: 0.6rem;
	}
	.commentaire {
		margin-bottom: 0.6rem;
		white-space: pre-line;
		overflow-wrap: anywhere;
	}
</style>

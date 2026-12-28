<!--
  **Supprimer son compte** (#2699), dans le pavé RGPD du profil.

  L'effacement est immédiat, sans intervention de l'administration (28/12/2026).
  Mot de passe exigé. La démonstration accepte le geste et garde le compte.
  Le retrait ne reste offert qu'aux demandes déposées avant cette date.

  ⚠️ Ce qui est effacé et ce qui reste (`consequences`) sont
  SERVIS par l'API (`utils/demande_suppression`) : le site et l'app lisent le même
  texte, et il dit ce que fait réellement la purge.

  Aucune prop, comme `TelemetrieRGPD` : le composant parle seul à l'API.
-->
<script lang="ts">
	import { goto } from '$app/navigation';
	import { CHEMIN_CONNEXION } from '#lib/redirection.ts';
	import {
		suppressionCompte,
		type EtatDemandeSuppression,
		type RaisonSuppression,
	} from '#lib/api/index.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtDate } from '#lib/date.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { currentUser, quandAuthResolue } from '#lib/stores/auth.ts';
	import MotDePasseActuel from '#lib/components/MotDePasseActuel.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { t } from '#lib/i18n/index.ts';

	let etat: EtatDemandeSuppression | null = null;
	let erreur = '';
	let formulaire = false;
	let motDePasse = '';
	let motif = '';
	let raison: RaisonSuppression | '' = '';
	let envoi = false;

	async function charger() {
		try {
			etat = await suppressionCompte.etat();
			erreur = '';
		} catch (e) {
			erreur = messageErreur(e);
		}
	}
	quandAuthResolue(charger);

	async function demander() {
		envoi = true;
		try {
			const { compte_efface } = await suppressionCompte.demander({
				mot_de_passe: motDePasse,
				effacement_immediat: true,
				raison: raison || null,
				motif: motif.trim() || null,
			});
			formulaire = false;
			motDePasse = '';
			motif = '';
			raison = '';
			if (compte_efface) {
				toast('success', $t('Votre compte a été supprimé.'));
				currentUser.set(null);
				await goto(CHEMIN_CONNEXION);
				return;
			}
			toast('info', $t('Démonstration : le compte est conservé.'));
			await charger();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			envoi = false;
		}
	}

	async function retirer() {
		envoi = true;
		try {
			await suppressionCompte.retirer();
			toast('info', $t('Demande de suppression retirée : votre compte est conservé.'));
			await charger();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			envoi = false;
		}
	}
</script>

<div class="bloc-suppression">
	<h3 class="titre-suppression">{$t('Supprimer mon compte')}</h3>
	{#if erreur}
		<p class="texte-suppression">
			{$t('Impossible de lire l’état de votre demande : {erreur}', { erreur })}
		</p>
	{:else if etat?.demande}
		<p class="texte-suppression">
			<PhraseBalisee
				phrase={$t('Demande de suppression envoyée le {date}.')}
				gras={{ date: fmtDate(etat.demande.cree_le) }}
			/>
			{$t('L’administration de la résidence la traite sous {n} jours au plus.', {
				n: fmtNombre(etat.demande.delai_annonce_jours),
			})}
		</p>
		<button type="button" class="btn btn-sm" disabled={envoi} on:click={retirer}>
			{$t('Retirer ma demande')}
		</button>
	{:else if etat && !formulaire}
		<p class="texte-suppression">
			{$t('La suppression est prise en compte immédiatement, sans retour arrière.')}
		</p>
		<button type="button" class="btn btn-sm btn-danger" on:click={() => (formulaire = true)}>
			{$t('Supprimer mon compte')}
		</button>
	{:else if etat}
		<form on:submit|preventDefault={demander}>
			<ul class="consequences">
				{#each etat.consequences as phrase, i (i)}
					<li>{phrase}</li>
				{/each}
			</ul>
			<MotDePasseActuel
				id="suppression-mdp"
				libelle={$t('Votre mot de passe, pour confirmer')}
				bind:valeur={motDePasse}
			/>
			<div class="field">
				<label for="suppression-raison">{$t('Raison (facultatif)')}</label>
				<select id="suppression-raison" bind:value={raison}>
					<option value="">{$t('Non précisée')}</option>
					{#each etat.raisons ?? [] as choix (choix.code)}
						<option value={choix.code}>{choix.libelle}</option>
					{/each}
				</select>
			</div>
			<div class="field">
				<label for="suppression-motif">{$t('Commentaire (facultatif)')}</label>
				<textarea id="suppression-motif" rows="2" maxlength="1000" bind:value={motif}></textarea>
			</div>
			<p class="texte-suppression">
				{$t('La raison et le commentaire sont transmis au gestionnaire du site, sans votre nom.')}
			</p>
			<div class="actions-suppression">
				<button type="submit" class="btn btn-sm btn-danger" disabled={envoi || !motDePasse}>
					{$t('Supprimer définitivement mon compte')}
				</button>
				<button
					type="button"
					class="btn btn-sm"
					on:click={() => {
						formulaire = false;
						motDePasse = '';
					}}
				>
					{$t('Annuler')}
				</button>
			</div>
		</form>
	{/if}
</div>

<style>
	.bloc-suppression {
		margin-top: 1rem;
		padding-top: 0.75rem;
		border-top: 1px solid var(--color-warning-bordure);
	}
	.titre-suppression {
		font-size: var(--fs-md);
		font-weight: 600;
		margin: 0 0 0.4rem;
	}
	.texte-suppression {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin: 0 0 0.6rem;
	}
	.consequences {
		font-size: var(--fs-sm);
		margin: 0 0 0.75rem;
		padding-left: 1.2rem;
	}
	.consequences li + li {
		margin-top: 0.3rem;
	}
	.actions-suppression {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
</style>

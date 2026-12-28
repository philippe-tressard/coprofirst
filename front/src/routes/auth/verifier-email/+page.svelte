<!--
  Le lien reçu par courriel : vérifier l'adresse d'une inscription, ou en confirmer une nouvelle.

  Il se sert par un GESTE, jamais à l'ouverture (#4235) — la règle du lien de secours d'une
  passkey, et sa raison : `auth/passkeys-secours`.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { auth as authApi } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import RenvoiVerification from '#lib/components/RenvoiVerification.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { getSiteNom } from '#lib/stores/pageConfig.ts';
	import { t } from '#lib/i18n/index.ts';

	const _siteNom = getSiteNom();

	let status: 'attente' | 'loading' | 'success' | 'error' | 'expired' = 'attente';
	let token = '';
	/** Le lien confirmait une NOUVELLE adresse (#1549), pas une inscription. */
	let changementAdresse = false;
	let errorMessage = '';

	onMount(() => {
		token = page.url.searchParams.get('token') ?? '';
		if (!token) {
			status = 'error';
			errorMessage = $t('Lien de vérification invalide.');
		}
	});

	async function confirmerAdresse() {
		status = 'loading';
		try {
			const reponse = await authApi.verifierEmail(token);
			changementAdresse = !!reponse?.changement_adresse;
			status = 'success';
		} catch (e) {
			status = 'expired';
			errorMessage = messageErreur(e, $t('Lien de vérification invalide ou expiré.'));
		}
	}
</script>

<svelte:head><title>{$t('Vérification e-mail')} — {_siteNom}</title></svelte:head>

<div class="auth-page">
	<div class="auth-card card">
		<EnteteAuthentification sousTitre={$t('Vérification de l’adresse e-mail')} />

		{#if status === 'attente'}
			<p class="explication centre">
				{$t('Pressez ce bouton pour confirmer que cette adresse e-mail est la vôtre.')}
			</p>
			<div class="lien-retour">
				<button type="button" class="btn btn-primary" on:click={confirmerAdresse}>
					{$t('Confirmer mon adresse')}
				</button>
			</div>
		{:else if status === 'loading'}
			<div class="attente">
				<EtatListe chargement messageChargement={$t('Vérification en cours…')} />
			</div>
		{:else if status === 'success'}
			<div class="alert alert-success">
				{#if changementAdresse}
					<strong>{$t('Nouvelle adresse confirmée !')}</strong><br />
					{$t(
						'C’est désormais avec elle que vous vous connectez, et elle qui reçoit les courriels du site.',
					)}
				{:else}
					<strong>{$t('Adresse e-mail vérifiée !')}</strong><br />
					{$t(
						'Votre adresse a été confirmée. Votre compte est maintenant en attente de validation par le conseil syndical.',
					)}<br />
					{$t("Vous recevrez un e-mail dès qu'il sera activé.")}
				{/if}
			</div>
			<div class="lien-retour">
				<a href="/auth/connexion" class="btn btn-primary">{$t('Retour à la connexion')}</a>
			</div>
		{:else if status === 'expired'}
			<div class="alert alert-error">
				{errorMessage}
			</div>
			<div class="bloc-renvoi">
				<p class="explication">{$t('Vous pouvez demander un nouveau lien de vérification :')}</p>
				<RenvoiVerification />
			</div>
			<div class="lien-retour">
				<a href="/auth/connexion" class="text-muted-md">{$t('Retour à la connexion')}</a>
			</div>
		{:else}
			<div class="alert alert-error">{errorMessage}</div>
			<div class="lien-retour">
				<a href="/auth/connexion" class="btn btn-outline">{$t('Retour à la connexion')}</a>
			</div>
		{/if}
	</div>
</div>

<style>
	/*  L'attente est celle d'`EtatListe` (#2975) ; la carte la centre, comme le reste. */
	.attente,
	.centre {
		text-align: center;
	}
	.lien-retour {
		text-align: center;
		margin-top: 1rem;
	}
	.bloc-renvoi {
		margin-top: 1.5rem;
	}
	.explication {
		font-size: var(--fs-base);
		color: var(--color-text-muted);
		margin-bottom: 0.75rem;
	}
</style>

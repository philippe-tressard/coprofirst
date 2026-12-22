<!--
  Le lien de secours de l'administrateur qui a perdu l'appareil de sa passkey (#3775, lot 1b).

  Le lien arrive par courriel, demandé depuis la connexion sur la preuve du mot de passe.
  Il est servi par un GESTE, jamais à l'ouverture : les messageries ouvrent les liens
  qu'elles reçoivent pour les analyser, et un lien servi à l'ouverture serait consommé
  avant que la personne le voie. Servi, il retire les passkeys du compte et ferme ses
  sessions ; la connexion par mot de passe mène ensuite à l'enregistrement d'une nouvelle
  (`api/app/auth/passkey_admin.py`).
-->
<script lang="ts">
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import { passkeys as passkeysApi } from '#lib/api/passkeys.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { CHEMIN_CONNEXION } from '#lib/redirection.ts';
	import { getSiteNom } from '#lib/stores/pageConfig.ts';
	import { t } from '#lib/i18n/index.ts';

	export let data: { jeton: string };

	const _siteNom = getSiteNom();
	let etat: 'attente' | 'en-cours' | 'fait' | 'refus' = data.jeton ? 'attente' : 'refus';
	let erreur = data.jeton
		? ''
		: $t('Ce lien n’est plus valable : demandez-en un nouveau depuis la page de connexion.');

	async function retirer() {
		etat = 'en-cours';
		try {
			await passkeysApi.servirSecours(data.jeton);
			etat = 'fait';
		} catch (e) {
			erreur = messageErreur(e);
			etat = 'refus';
		}
	}
</script>

<svelte:head><title>{$t('Passkey perdue')} — {_siteNom}</title></svelte:head>

<div class="auth-page">
	<div class="auth-card card">
		<EnteteAuthentification sousTitre={$t('Passkey perdue')} />

		{#if etat === 'fait'}
			<div class="alert alert-success">
				{$t(
					'Les passkeys de votre compte sont retirées, et ses sessions fermées. Connectez-vous avec votre mot de passe : une nouvelle passkey vous sera demandée.',
				)}
			</div>
		{:else if etat === 'refus'}
			<div class="alert alert-error">{erreur}</div>
		{:else}
			<p class="auth-consigne">
				{$t(
					'Ce bouton retire toutes les passkeys de votre compte d’administrateur et ferme ses sessions ouvertes. Vous enregistrerez ensuite une nouvelle passkey sur l’appareil que vous avez en main.',
				)}
			</p>
			<div class="btn-wrapper">
				<button
					type="button"
					class="btn btn-danger"
					disabled={etat === 'en-cours'}
					on:click={retirer}
				>
					{etat === 'en-cours' ? $t('Retrait…') : $t('Retirer mes passkeys')}
				</button>
			</div>
		{/if}
		<div class="btn-wrapper">
			<a href={CHEMIN_CONNEXION} class="btn btn-outline">{$t('Retour à la connexion')}</a>
		</div>
	</div>
</div>

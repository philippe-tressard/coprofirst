<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth as authApi, aiguillage, ApiError } from '#lib/api/index.ts';
	import { REFUS } from '#lib/api/refus.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { setUser } from '#lib/stores/auth.ts';
	import { destinationApresConnexion } from '#lib/redirection.ts';
	import { menerAuChangement } from '#lib/mot-de-passe-temporaire.ts';
	import {
		loadSiteConfig,
		configStore,
		modeDemoStore,
		siteNomStore,
	} from '#lib/stores/pageConfig.ts';
	import BandeauInstallation from '#lib/components/BandeauInstallation.svelte';
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import ChampMotDePasse from '#lib/components/ChampMotDePasse.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import AiguillageCopropriete from '#lib/components/AiguillageCopropriete.svelte';
	import EncartAppIos from '#lib/components/EncartAppIos.svelte';
	import { NOM_PLATEFORME } from '#lib/plateforme.ts';
	import { t } from '#lib/i18n/index.ts';

	//  L'hôte COMMUN d'une installation à plusieurs copropriétés (#1894) : l'écran
	//  demande d'abord laquelle, puis y renvoie. Partout ailleurs la route répond
	//  `hote_commun: false`, et le formulaire reste celui de la copropriété — un
	//  échec le laisse aussi.
	let hoteCommun = false;

	onMount(async () => {
		loadSiteConfig();
		try {
			hoteCommun = (await aiguillage.etat()).hote_commun === true;
		} catch {
			hoteCommun = false;
		}
	});

	//  L'hôte commun n'est l'espace d'AUCUNE résidence : il porte le nom de la plateforme.
	$: _siteNom = hoteCommun ? NOM_PLATEFORME : $siteNomStore;
	//  Le sous-titre du PRODUIT se dit dans la langue du lecteur ; celui que la copropriété a
	//  réécrit reste dans la sienne (#3354). Le fait vient de l'API (`utils/sous_titre_connexion`) :
	//  l'écran ne compare rien au texte par défaut.
	$: sousTitreReecrit = $configStore['login_sous_titre_reecrit'] === '1';
	$: loginSousTitre = hoteCommun
		? ''
		: sousTitreReecrit
			? ($configStore['login_sous_titre'] ?? '')
			: $t('Votre espace numérique de résidence');

	let email = '';
	let password = '';
	let error = '';
	let loading = false;
	let emailNotVerified = false;
	let resendDone = false;
	let resendLoading = false;

	async function submit() {
		error = '';
		emailNotVerified = false;
		resendDone = false;
		loading = true;
		email = email.trim().toLowerCase();
		try {
			const user = await authApi.login(email, password);
			setUser(user);
			//  Un mot de passe temporaire (#3019) se change avant d'entrer.
			if (user.mot_de_passe_a_changer) menerAuChangement();
			else goto(destinationApresConnexion());
		} catch (e) {
			if (e instanceof ApiError && e.code === REFUS.adresseNonVerifiee) emailNotVerified = true;
			error = messageErreur(e, $t('Erreur de connexion'));
		} finally {
			loading = false;
		}
	}

	async function resendVerification() {
		resendLoading = true;
		try {
			await authApi.renvoyerVerification(email);
			resendDone = true;
		} catch {
			resendDone = true;
		} finally {
			resendLoading = false;
		}
	}
</script>

<svelte:head><title>{$t('Connexion')} — {_siteNom}</title></svelte:head>

<div class="auth-page">
	<div class="auth-card card">
		<EnteteAuthentification
			titre={_siteNom}
			sousTitre={loginSousTitre}
			langueSousTitre={sousTitreReecrit ? 'fr' : undefined}
		/>

		<!--  La démo publique (#1906, #1932) : le bandeau le dit, et l'on se connecte par
		      le formulaire, avec les identifiants publiés sur la page « Démo » du site
		      vitrine. L'inscription et le mot de passe oublié y sont fermés au serveur.
		      Une installation suspendue (R6 #1882) le dit aussi, avant la connexion. -->
		<BandeauInstallation dansCarte />

		{#if hoteCommun}
			<AiguillageCopropriete />
		{:else}
			{#if error}
				<div class="alert alert-error">
					{error}
					{#if emailNotVerified}
						<div class="renvoi">
							{#if resendDone}
								<span class="text-muted-md">
									{$t(
										'Un nouveau lien a été envoyé si un compte non vérifié existe pour cette adresse.',
									)}
								</span>
							{:else}
								<button
									type="button"
									class="btn btn-sm btn-outline btn-renvoi"
									disabled={resendLoading}
									on:click={resendVerification}
								>
									{resendLoading ? $t('Envoi…') : $t('Renvoyer le lien de vérification')}
								</button>
							{/if}
						</div>
					{/if}
				</div>
			{/if}

			<form on:submit|preventDefault={submit}>
				<div class="field">
					<label for="email">{$t('Email')}<EtoileRequis vide={!email} /></label>
					<input id="email" type="email" bind:value={email} required autocomplete="email" />
				</div>

				<ChampMotDePasse
					id="password"
					libelle={$t('Mot de passe')}
					bind:valeur={password}
					autocomplete="current-password"
				/>

				<div class="btn-wrapper">
					<button class="btn btn-primary" type="submit" disabled={loading}>
						{loading ? $t('Connexion…') : $t('Se connecter')}
					</button>
				</div>
			</form>

			{#if !$modeDemoStore}
				<div class="auth-links">
					<a href="/auth/mot-de-passe-oublie">{$t('Mot de passe oublié ?')}</a>
					<span>·</span>
					<a href="/auth/inscription">{$t('Créer un compte')}</a>
				</div>
			{/if}
		{/if}

		<EncartAppIos />

		<div class="auth-legal">
			<a href="/mentions-legales">{$t('Mentions légales')}</a>
			<span>·</span>
			<a href="/politique-de-confidentialite">{$t('Politique de confidentialité')}</a>
		</div>
	</div>
</div>

<style>
	/*  `.auth-page`, `.auth-card` (28/08/2026) et `.btn-wrapper` (09/09/2026) :
	    dans `styles/authentification.css` ; l'en-tête, dans `EnteteAuthentification`
	    (#2357). Ils étaient écrits ici, à l'inscription et dans les deux écrans de
	    mot de passe — le squelette avait été consolidé, pas ce qui l'habille. */

	.btn-wrapper .btn {
		padding-left: 2.5rem;
		padding-right: 2.5rem;
	}

	.auth-links {
		display: flex;
		justify-content: center;
		gap: 0.5rem;
		margin-top: 1rem;
		font-size: var(--fs-base);
	}

	.auth-legal {
		display: flex;
		justify-content: center;
		gap: 0.5rem;
		margin-top: 1.25rem;
		font-size: var(--fs-xs);
		color: var(--color-text-muted);
	}
	.renvoi {
		margin-top: 0.5rem;
	}
	.btn-renvoi {
		margin-top: 0.25rem;
	}
</style>

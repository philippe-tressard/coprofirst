<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth as authApi, aiguillage, ApiError } from '#lib/api/index.ts';
	import { REFUS } from '#lib/api/refus.ts';
	import { passkeys as passkeysApi } from '#lib/api/passkeys.ts';
	import type { User } from '#lib/api/types.ts';
	import {
		PasskeyAnnulee,
		messageAppareil,
		passkeysDisponibles,
		presenterPasskey,
	} from '#lib/passkeys.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { setUser } from '#lib/stores/auth.ts';
	import { destinationApresConnexion } from '#lib/redirection.ts';
	import { menerAuChangement } from '#lib/mot-de-passe-temporaire.ts';
	import { menerALaPasskey } from '#lib/passkey-obligatoire.ts';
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

	//  Les passkeys (#3775) : le bouton ne s'offre que là où le navigateur sait les
	//  présenter — lu au montage, il n'y a pas de fenêtre au rendu du serveur.
	let passkeysOffertes = false;

	onMount(async () => {
		loadSiteConfig();
		passkeysOffertes = passkeysDisponibles();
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
	//  Le mot de passe seul d'un administrateur qui entre par sa passkey (#3775) : l'écran
	//  dit d'utiliser la passkey, et offre le lien de secours si l'appareil est perdu.
	let passkeyExigee = false;
	let secoursEnCours = false;
	let secoursEnvoye = false;

	/**  Ce qui suit une session ouverte — par mot de passe ou par passkey, le même chemin. */
	function entrer(user: User) {
		setUser(user);
		//  Un mot de passe temporaire (#3019) se change avant d'entrer.
		if (user.mot_de_passe_a_changer) menerAuChangement();
		//  L'administrateur inscrit après le lot 1b enregistre d'abord sa passkey (#3775).
		else if (user.passkey_a_enregistrer) menerALaPasskey();
		else goto(destinationApresConnexion());
	}

	let passkeyEnCours = false;

	/**  Entrer par passkey : aucune adresse à saisir, l'appareil propose les siennes. */
	async function entrerParPasskey() {
		error = '';
		emailNotVerified = false;
		passkeyEnCours = true;
		try {
			const options = await passkeysApi.defiConnexion();
			entrer(await passkeysApi.entrer(await presenterPasskey(options)));
		} catch (e) {
			//  Une fenêtre fermée n'est pas une erreur : l'écran reste tel qu'il était. Un refus
			//  du navigateur (autre adresse que celle du site) se dit.
			if (!(e instanceof PasskeyAnnulee))
				error = messageAppareil(e) ?? messageErreur(e, $t('Erreur de connexion'));
		} finally {
			passkeyEnCours = false;
		}
	}

	async function submit() {
		error = '';
		emailNotVerified = false;
		passkeyExigee = false;
		secoursEnvoye = false;
		resendDone = false;
		loading = true;
		email = email.trim().toLowerCase();
		try {
			entrer(await authApi.login(email, password));
		} catch (e) {
			if (e instanceof ApiError && e.code === REFUS.adresseNonVerifiee) emailNotVerified = true;
			if (e instanceof ApiError && e.code === REFUS.passkeyExigee) passkeyExigee = true;
			error = messageErreur(e, $t('Erreur de connexion'));
		} finally {
			loading = false;
		}
	}

	/**  L'appareil de la passkey est perdu : un lien part à l'adresse du compte, sur la
	 *  preuve du mot de passe saisi, pour retirer ses passkeys. */
	async function demanderSecours() {
		secoursEnCours = true;
		try {
			await passkeysApi.demanderSecours(email, password);
			secoursEnvoye = true;
		} catch (e) {
			error = messageErreur(e, $t('Erreur de connexion'));
			passkeyExigee = false;
		} finally {
			secoursEnCours = false;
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
					{#if passkeyExigee}
						<div class="renvoi">
							{#if secoursEnvoye}
								<span class="text-muted-md">
									{$t(
										'Un lien vient de partir à votre adresse : il retire les passkeys de votre compte. Il est valable 30 minutes.',
									)}
								</span>
							{:else}
								<button
									type="button"
									class="btn btn-sm btn-outline btn-renvoi"
									disabled={secoursEnCours}
									on:click={demanderSecours}
								>
									{secoursEnCours ? $t('Envoi…') : $t('J’ai perdu l’appareil de ma passkey')}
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

			<!--  Facultatif (#3775) : le mot de passe ouvre toujours la session. Fermé en
			      démo, où personne ne peut enregistrer de passkey. -->
			{#if passkeysOffertes && !$modeDemoStore}
				<div class="btn-wrapper autre-entree">
					<button
						class="btn btn-outline"
						type="button"
						disabled={passkeyEnCours || loading}
						aria-busy={passkeyEnCours}
						on:click={entrerParPasskey}
					>
						{passkeyEnCours ? $t('Connexion…') : $t('Se connecter avec une passkey')}
					</button>
				</div>
			{/if}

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

	.autre-entree {
		margin-top: 0.75rem;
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

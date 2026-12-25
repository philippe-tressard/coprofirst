<!--
  Le retour de Google ou d'Apple (#3775, lot 2).

  La page rapporte au serveur ce que le fournisseur a rendu à cet onglet (`#lib/identites`),
  puis :
  - un compte est lié à cette identité → on entre, comme par mot de passe ;
  - aucun ne l'est → l'écran le dit et laisse CHOISIR : s'inscrire, ou se connecter à son
    compte existant pour le lier depuis le Profil. Jamais un rapprochement d'office sur
    l'adresse de courriel ;
  - on venait du Profil → le lien est posé, retour au Profil ;
  - la personne a renoncé, ou le retour n'est pas celui de cet onglet → on le dit.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import RenvoiVerification from '#lib/components/RenvoiVerification.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { ApiError } from '#lib/api/index.ts';
	import { identites, type RetourIdentite } from '#lib/api/identites.ts';
	import { REFUS } from '#lib/api/refus.ts';
	import { entrer } from '#lib/entree.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { garderInscription, lireRetour } from '#lib/identites.ts';
	import { CHEMIN_CONNEXION } from '#lib/redirection.ts';
	import { getSiteNom } from '#lib/stores/pageConfig.ts';
	import { t } from '#lib/i18n/index.ts';

	const _siteNom = getSiteNom();
	const NOMS: Record<string, string> = { google: 'Google', apple: 'Apple' };

	let etat: 'en-cours' | 'inconnu' | 'refus' = 'en-cours';
	let erreur = '';
	let nom = '';
	let liaison = false;
	let adresseNonVerifiee = false;

	onMount(async () => {
		const { retour, usage } = lireRetour();
		liaison = usage === 'liaison';
		if (!retour) {
			erreur = $t('La connexion a été interrompue. Vous pouvez recommencer.');
			etat = 'refus';
			return;
		}
		try {
			await (liaison ? lier(retour) : ouvrir(retour));
		} catch (e) {
			adresseNonVerifiee = e instanceof ApiError && e.code === REFUS.adresseNonVerifiee;
			erreur = messageErreur(e, $t('Erreur de connexion'));
			etat = 'refus';
		}
	});

	async function lier(retour: RetourIdentite) {
		const lien = await identites.lier(retour);
		toast('success', $t('{nom} est lié à votre compte.', { nom: lien.nom }));
		await goto('/profil');
	}

	async function ouvrir(retour: RetourIdentite) {
		const entree = await identites.entrer(retour);
		if (entree.utilisateur) return entrer(entree.utilisateur);
		nom = NOMS[entree.fournisseur] ?? entree.fournisseur;
		if (entree.inscription)
			garderInscription({
				jeton: entree.inscription,
				navigateur: retour.navigateur,
				nom,
				email: entree.email,
			});
		etat = 'inconnu';
	}
</script>

<svelte:head><title>{$t('Connexion')} — {_siteNom}</title></svelte:head>

<div class="auth-page">
	<div class="auth-card card">
		<EnteteAuthentification sousTitre={$t('Connexion')} />

		{#if etat === 'en-cours'}
			<EtatListe chargement messageChargement={$t('Connexion…')} />
		{:else if etat === 'inconnu'}
			<p class="auth-consigne">
				{$t('Votre compte {nom} n’est encore lié à aucun compte de ce site.', { nom })}
			</p>
			<div class="btn-wrapper">
				<a href="/auth/inscription" class="btn btn-primary">
					{$t('Créer un compte avec {nom}', { nom })}
				</a>
			</div>
			<p class="auth-consigne deja">
				{$t(
					'Vous avez déjà un compte ici ? Connectez-vous comme d’habitude, puis liez {nom} depuis votre profil.',
					{ nom },
				)}
			</p>
			<div class="btn-wrapper">
				<a href={CHEMIN_CONNEXION} class="btn btn-outline">{$t('J’ai déjà un compte')}</a>
			</div>
		{:else}
			<div class="alert alert-error">
				{erreur}
				{#if adresseNonVerifiee}
					<RenvoiVerification />
				{/if}
			</div>
			<div class="btn-wrapper">
				{#if liaison}
					<a href="/profil" class="btn btn-outline">{$t('Retour au profil')}</a>
				{:else}
					<a href={CHEMIN_CONNEXION} class="btn btn-outline">{$t('Retour à la connexion')}</a>
				{/if}
			</div>
		{/if}
	</div>
</div>

<style>
	/*  La seconde consigne se rattache au bouton qui la suit, pas à celui d'avant. */
	.deja {
		margin: 1.5rem 0 0.75rem;
	}
</style>

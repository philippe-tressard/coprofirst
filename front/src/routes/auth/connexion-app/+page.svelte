<!--
  Se connecter à l'app CoproFirst par le navigateur, avec sa passkey (#3905).

  L'app ouvre cette page : une passkey ne se présente dans une app que pour les sites inscrits
  à sa construction, le navigateur la présente sur tous. La page :
  - ignore toute session du navigateur, et n'en ouvre aucune : seule une passkey présentée
    ICI, par un geste, donne un code à l'app ;
  - n'appelle le serveur qu'au bouton : l'ouvrir ne fait rien ;
  - ne demande AUCUN mot de passe — une app hostile pourrait afficher cette page dans son
    propre cadre, et le lire ;
  - `no-referrer` : le site de l'éditeur, où le retour aboutit si l'app ne l'a pas pris,
    n'apprend pas de quelle résidence on vient.
-->
<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import CadreAuthentification from '#lib/components/CadreAuthentification.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { connexionApp } from '#lib/api/connexion-app.ts';
	import {
		adresseDeRetour,
		type DemandeDeLApp,
		DUREE_DU_CODE_MS,
		lireDemande,
	} from '#lib/connexion-app.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import {
		messageAppareil,
		PasskeyAnnulee,
		passkeysDisponibles,
		presenterPasskey,
	} from '#lib/passkeys.ts';
	import { t } from '#lib/i18n/index.ts';

	let etat: 'lecture' | 'attente' | 'en-cours' | 'remis' | 'fin' = 'lecture';
	let demande: DemandeDeLApp | null = null;
	let retour = '';
	let erreur = '';
	let echeance: ReturnType<typeof setTimeout> | undefined;

	onMount(() => {
		demande = lireDemande();
		if (!demande)
			finir($t('Cette page s’ouvre depuis l’app. Recommencez la connexion dans l’app.'));
		else if (!passkeysDisponibles())
			finir($t('Ce navigateur ne sait pas présenter une passkey. Revenez dans l’app.'));
		else etat = 'attente';
	});
	onDestroy(() => clearTimeout(echeance));

	/**  Rien de plus à faire ici : la suite est dans l'app. */
	function finir(raison: string) {
		erreur = raison;
		retour = '';
		etat = 'fin';
	}

	async function presenter() {
		if (!demande) return;
		erreur = '';
		etat = 'en-cours';
		try {
			const reponse = await presenterPasskey(await connexionApp.defi(demande.condense));
			retour = adresseDeRetour(await connexionApp.code(reponse), demande.etat);
			etat = 'remis';
			echeance = setTimeout(
				() => finir($t('La demande a expiré. Recommencez la connexion dans l’app.')),
				DUREE_DU_CODE_MS,
			);
			if (!demande.parLien) window.location.assign(retour);
		} catch (e) {
			//  Un geste annulé sur l'appareil n'est pas une erreur : le bouton revient.
			if (!(e instanceof PasskeyAnnulee))
				erreur = messageAppareil(e) ?? messageErreur(e, $t('Erreur de connexion'));
			etat = 'attente';
		}
	}
</script>

<svelte:head><meta name="referrer" content="no-referrer" /></svelte:head>

<CadreAuthentification titre={$t('Connexion à l’app CoproFirst')}>
	{#if erreur}
		<div class="alert alert-error" role="alert">{erreur}</div>
	{/if}
	{#if etat === 'lecture'}
		<EtatListe chargement />
	{:else if etat === 'remis'}
		<p class="auth-consigne">{$t('C’est fait. Revenez dans l’app pour continuer.')}</p>
		<div class="btn-wrapper">
			<a href={retour} class="btn btn-primary" rel="noreferrer">{$t('Revenir dans l’app')}</a>
		</div>
	{:else if etat !== 'fin'}
		<p class="auth-consigne">
			{$t('Ne continuez que si vous venez de le demander dans l’app.')}
		</p>
		<div class="btn-wrapper">
			<button
				type="button"
				class="btn btn-primary"
				disabled={etat === 'en-cours'}
				aria-busy={etat === 'en-cours'}
				on:click={presenter}
			>
				{etat === 'en-cours' ? $t('Connexion…') : $t('Continuer avec ma passkey')}
			</button>
		</div>
	{/if}
</CadreAuthentification>

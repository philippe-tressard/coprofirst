<!--
  Le mot de passe redemandé avant un geste sensible (#3775) — ou, pour qui n'en a pas, le
  moyen d'en choisir un.

  Un compte créé par Google ou Apple naît sans mot de passe. L'API refuse alors tout geste
  qui le redemande (`api/app/auth/preuve_identite.py`) : montrer le champ mènerait à un
  refus. L'écran suit le champ servi `sans_mot_de_passe` et envoie, d'ici, le même lien que
  « Mot de passe oublié », à l'adresse du compte.

  Le champ manquant laisse la saisie vide : le bouton du formulaire reste désactivé.
-->
<script lang="ts">
	import ChampMotDePasse from '#lib/components/ChampMotDePasse.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { auth as authApi } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { currentUser } from '#lib/stores/auth.ts';
	import { t } from '#lib/i18n/index.ts';

	export let id: string;
	export let valeur = '';
	/** Sans lui, « Mot de passe actuel », traduit au rendu. */
	export let libelle: string | undefined = undefined;

	let envoi = false;
	let envoye = false;

	async function demanderLeLien() {
		if (!$currentUser) return;
		envoi = true;
		try {
			await authApi.requestPasswordReset({ email: $currentUser.email });
			envoye = true;
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			envoi = false;
		}
	}
</script>

{#if $currentUser?.sans_mot_de_passe}
	<div class="sans-mot-de-passe">
		{#if envoye}
			<p class="aide" role="status">
				{$t(
					'Un lien vient de partir à {adresse}. Il vous fait choisir votre mot de passe ; vous vous reconnecterez ensuite.',
					{ adresse: $currentUser.email },
				)}
			</p>
		{:else}
			<p class="aide">
				{$t(
					'Votre compte n’a pas de mot de passe : vous en choisissez un par un lien reçu par courriel. Google ou Apple continuera de vous connecter.',
				)}
			</p>
			<button
				type="button"
				class="btn btn-sm btn-outline"
				disabled={envoi}
				aria-busy={envoi}
				on:click={demanderLeLien}
			>
				{envoi ? $t('Envoi…') : $t('Recevoir le lien')}
			</button>
		{/if}
	</div>
{:else}
	<ChampMotDePasse
		{id}
		libelle={libelle ?? $t('Mot de passe actuel')}
		bind:valeur
		autocomplete="current-password"
	/>
{/if}

<style>
	.sans-mot-de-passe {
		margin: 0.75rem 0 1rem;
	}
	.sans-mot-de-passe .btn {
		margin-top: 0.5rem;
	}
</style>

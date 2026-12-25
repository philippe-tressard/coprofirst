<!--
  « Renvoyer le lien de vérification », sous le refus d'un compte dont l'adresse n'est pas
  confirmée. La connexion par mot de passe connaît l'adresse saisie (`email`) ; un retour de
  Google ou d'Apple, comme un lien échu, ne la connaît pas et la demande (#3775). La réponse est la même que le
  compte existe ou non.
-->
<script lang="ts">
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { auth as authApi } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  L'adresse déjà saisie ; vide, l'écran la demande. */
	export let email = '';

	const aDemander = email === '';
	let fait = false;
	let enCours = false;

	async function renvoyer() {
		enCours = true;
		try {
			await authApi.renvoyerVerification(email.trim().toLowerCase());
		} catch {
			//  Même réponse dans tous les cas : rien ne dit si ce compte existe.
		} finally {
			fait = true;
			enCours = false;
		}
	}
</script>

<form class="renvoi" on:submit|preventDefault={renvoyer}>
	{#if fait}
		<span class="text-muted-md">
			{$t('Un nouveau lien a été envoyé si un compte non vérifié existe pour cette adresse.')}
		</span>
	{:else}
		{#if aDemander}
			<div class="field">
				<label for="renvoi-email">{$t('Email')}<EtoileRequis vide={!email} /></label>
				<input id="renvoi-email" type="email" bind:value={email} required autocomplete="email" />
			</div>
		{/if}
		<button type="submit" class="btn btn-sm btn-outline btn-renvoi" disabled={enCours}>
			{enCours ? $t('Envoi…') : $t('Renvoyer le lien de vérification')}
		</button>
	{/if}
</form>

<style>
	.renvoi {
		margin-top: 0.75rem;
	}
	.btn-renvoi {
		margin-top: 0.25rem;
	}
</style>

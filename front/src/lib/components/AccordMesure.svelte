<!--
  **La question de la mesure d'audience, et ses deux réponses** (#4226) — la même à la
  connexion (`QuestionMesure`) et au profil (`TelemetrieRGPD`).

  🔴 « Oui » et « Non » ont la même apparence, et rien n'est choisi d'avance : refuser doit
  être aussi simple qu'accepter, et retirer son accord aussi simple que le donner (RGPD
  art. 7-3, CNIL). Pas de `btn-primary` sur l'un des deux.
-->
<script lang="ts">
	import { reponseMesure, repondreMesure } from '#lib/accord-mesure.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { currentUser } from '#lib/stores/auth.ts';
	import { toast } from '#lib/components/Toast.svelte';

	/** Appelé une fois la réponse enregistrée. */
	export let onRepondu: () => void = () => {};
	/** « Plus tard », dans la boîte seulement : ni une réponse ni un refus (#4287). */
	export let onPlusTard: (() => void) | null = null;
	/** Dans la boîte de l'ouverture : les réponses restent visibles pendant qu'on défile (#4255). */
	export let enBoite = false;

	let envoi = false;
	$: reponse = reponseMesure($currentUser);

	async function repondre(accepte: boolean) {
		envoi = true;
		try {
			await repondreMesure($currentUser, accepte);
			toast(
				'success',
				accepte
					? $t('Votre accord est enregistré.')
					: $t(
							'C’est noté : vos visites sont comptées sans votre nom, et vos données de navigation sont effacées.',
						),
			);
			onRepondu();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			envoi = false;
		}
	}
</script>

<p class="texte-accord">
	{$t(
		"Acceptez-vous que les pages que vous ouvrez soient rattachées à votre compte ? L'administration du site voit alors qui utilise le site et quels comptes ne viennent plus. Ces données restent sur le site et ne sont jamais partagées avec des tiers.",
	)}
</p>
<p class="texte-accord">
	{$t(
		'Si vous répondez « Non », vos visites sont seulement comptées, sans votre nom, et ce qui était rattaché à votre compte est effacé. Vous pouvez changer d’avis dans votre profil.',
	)}
</p>
<!--  À quoi sert un Oui (#4255) : dit, sans presser. Les deux réponses gardent leur poids. -->
<p class="texte-accord">
	{$t(
		'Votre accord aide à voir ce qui sert vraiment et à améliorer le site. Sans ces informations, ce sera plus difficile. Vous restez libre de votre réponse.',
	)}
</p>
<div class="pied" class:en-boite={enBoite}>
	<div class="reponses" role="group" aria-label={$t('Votre réponse')}>
		<button
			type="button"
			class="btn btn-outline"
			aria-pressed={!enBoite && reponse === 'oui'}
			disabled={envoi}
			on:click={() => repondre(true)}
		>
			{$t('Oui, avec mon nom')}
		</button>
		<button
			type="button"
			class="btn btn-outline"
			aria-pressed={!enBoite && reponse === 'non'}
			disabled={envoi}
			on:click={() => repondre(false)}
		>
			{$t('Non, anonyme')}
		</button>
	</div>
	{#if onPlusTard}
		<button type="button" class="btn btn-sm plus-tard" disabled={envoi} on:click={onPlusTard}>
			{$t('Plus tard')}
		</button>
	{/if}
</div>

<style>
	.texte-accord {
		margin: 0 0 0.75rem;
		line-height: 1.5;
	}
	.reponses {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	/*  Collées au bas de la boîte tant que leur place est plus bas : un petit téléphone les
	    montre d'emblée, le texte défile derrière elles. */
	.pied.en-boite {
		position: sticky;
		bottom: 0;
		padding-block: 0.5rem;
		background: var(--color-surface);
	}
	.plus-tard {
		display: block;
		margin: 0.25rem auto 0;
		border-color: transparent;
		background: transparent;
		color: var(--color-text-muted);
		text-decoration: underline;
	}
	.reponses .btn {
		flex: 1 1 9rem;
		justify-content: center;
		min-height: 2.75rem; /* la cible du doigt, pour les deux */
		border-color: var(--color-border-champ);
	}
	.reponses .btn[aria-pressed='true'] {
		border-color: var(--color-primary);
		box-shadow: inset 0 0 0 1px var(--color-primary);
		font-weight: 700;
	}
</style>

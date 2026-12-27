<!--
  La question posée avant d'ajouter ou de retirer un rôle (Admin › Utilisateurs) : quel
  rôle, à quel compte, et ce qui s'ensuit — la perte de l'administration pour soi, la
  notification pour un autre.

  Extrait d'`OngletUtilisateurs` le 14/12/2026 (#3499) : l'onglet était à 496 lignes, et
  la phrase, écrite en quatre fragments autour de deux `<strong>`, ne pouvait se
  recomposer en une clé sans le faire déborder.
-->
<script lang="ts">
	import type { UtilisateurAdmin } from '#lib/api/index.ts';
	import Modale from '#lib/components/Modale.svelte';
	import MotDePasseActuel from '#lib/components/MotDePasseActuel.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { libelleRole } from '#lib/roles.ts';
	import { aRole, currentUser } from '#lib/stores/auth.ts';
	import { t } from '#lib/i18n/index.ts';

	export let demande: { user: UtilisateurAdmin; role: string; action: 'ajouter' | 'retirer' };

	export let onAnnuler: () => void;
	/** Rend la main à l'onglet, avec le mot de passe s'il est demandé. */
	export let onConfirmer: (motDePasse?: string) => Promise<void>;

	let motDePasse = '';
	let enCours = false;

	//  L'API dit quels rôles le demandent (`gestes_roles.sous_preuve`).
	$: sousPreuve =
		demande.action === 'ajouter' &&
		!!demande.user.gestes_roles?.sous_preuve?.includes(demande.role);
	$: pourSoi = demande.user.id === $currentUser?.id;

	async function valider() {
		if (sousPreuve && !motDePasse) return;
		enCours = true;
		await onConfirmer(sousPreuve ? motDePasse : undefined);
		enCours = false;
	}
</script>

<Modale titre={$t('Confirmer')} classeBoite="modal-box card modal-sm" on:fermer={onAnnuler}>
	<form on:submit|preventDefault={valider}>
		<p class="question-role">
			<PhraseBalisee
				phrase={demande.action === 'ajouter'
					? $t('Ajouter le rôle {role} à {compte} ?')
					: $t('Retirer le rôle {role} de {compte} ?')}
				gras={{
					role: libelleRole(demande.role, $t),
					compte: pourSoi ? $t('votre compte') : demande.user.nom_affiche,
				}}
			/>
			<br />
			{#if pourSoi && demande.action === 'retirer' && demande.role === 'admin'}
				<span class="text-muted-sm">
					{aRole(demande.user, 'operateur')
						? $t("Vous n'y garderez que la supervision de la plateforme.")
						: $t("Vous perdrez aussitôt l'accès à l'administration.")}
				</span>
			{:else if !pourSoi}
				<span class="text-muted-sm">{$t('Cette personne recevra une notification.')}</span>
			{/if}
			{#if sousPreuve}
				<br />
				<span class="text-muted-sm">
					{$t('Tous les administrateurs en seront prévenus par courriel.')}
				</span>
			{/if}
		</p>
		{#if sousPreuve}
			<MotDePasseActuel
				id="role-mot-de-passe"
				libelle={$t('Votre mot de passe')}
				bind:valeur={motDePasse}
			/>
		{/if}
		<div class="modal-footer">
			<button type="button" class="btn btn-outline" on:click={onAnnuler}>{$t('Annuler')}</button>
			<button
				class="btn btn-primary"
				disabled={enCours || (sousPreuve && !motDePasse)}
				aria-busy={enCours}
			>
				{$t('Confirmer')}
			</button>
		</div>
	</form>
</Modale>

<style>
	.question-role {
		font-size: var(--fs-base);
		margin-bottom: 1rem;
	}
</style>

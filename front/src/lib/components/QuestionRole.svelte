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
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { libelleRole } from '#lib/roles.ts';
	import { aRole, currentUser } from '#lib/stores/auth.ts';
	import { t } from '#lib/i18n/index.ts';

	export let demande: { user: UtilisateurAdmin; role: string; action: 'ajouter' | 'retirer' };

	$: pourSoi = demande.user.id === $currentUser?.id;
</script>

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
</p>

<style>
	.question-role {
		font-size: var(--fs-base);
		margin-bottom: 1rem;
	}
</style>

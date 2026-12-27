<!--
  LA CARTE D'ERREUR — le titre du statut, la phrase, « Retour à l'accueil », « Réessayer »
  quand le serveur ou l'écran a échoué, et le code (#2304, #4191).

  Deux pages la posent, et elles seules :
   - `routes/+error.svelte`, à la racine, SANS menu : une adresse inconnue n'a pas de squelette ;
   - `routes/(app)/+error.svelte`, À LA PLACE du seul écran en panne : le menu reste, les
     autres écrans s'ouvrent. Un vieil iPad qui ne sait pas afficher une page n'est pas
     mis à la porte du site.

  Le titre vient de `#lib/erreur-page`, la phrase de l'erreur elle-même : les hooks y ont
  mis la phrase française du statut, ou l'application la sienne.

  « Retour à l'accueil » vise `/`, qui trie : le tableau de bord pour un compte
  connecté, la connexion sinon. 🔒 `e2e/page-erreur.spec.ts`
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import { loadSiteConfig, siteNomStore } from '#lib/stores/pageConfig.ts';
	import { erreurDePage, erreurDuServeur } from '#lib/erreur-page.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	//  Le nom et le logo, si le rendu serveur ne les a pas apportés — comme
	//  à la connexion : la configuration est publique.
	onMount(loadSiteConfig);
</script>

<svelte:head><title>{$t(erreurDePage(page.status).titre)} — {$siteNomStore}</title></svelte:head>

<div class="auth-card card">
	<EnteteAuthentification
		titre={$t(erreurDePage(page.status).titre)}
		sousTitre={$t(page.error?.message || erreurDePage(page.status).phrase)}
	/>
	<div class="btn-wrapper">
		<a href="/" class="btn btn-primary">{$t('Retour à l’accueil')}</a>
		{#if erreurDuServeur(page.status)}
			<button type="button" class="btn btn-outline" on:click={() => location.reload()}>
				{$t('Réessayer')}
			</button>
		{/if}
	</div>
	<p class="code-erreur">
		{$siteNomStore}{SEPARATEUR.point}{$t('erreur {code}', { code: page.status })}
	</p>
</div>

<style>
	/*  Le code, pour qui le signale — discret, sous les gestes. */
	.code-erreur {
		margin-top: 1.5rem;
		text-align: center;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
</style>

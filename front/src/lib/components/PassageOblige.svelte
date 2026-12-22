<!--
  L'écran d'un PASSAGE OBLIGÉ (`#lib/passage-oblige`) : un compte que l'API n'ouvre
  qu'après un geste — le mot de passe temporaire (#3019), la passkey de l'administrateur
  inscrit après le lot 1b (#3775).

  Hors du squelette `(app)` : son menu et ses chargements appelleraient ce que l'API
  refuse. Le compte est relu au montage ; s'il n'a plus rien à faire ici (`doitPasser`
  faux), on va où l'on allait. Le geste fait, la page appelle `entrer` (prop du slot) :
  le compte relu — `me()` renouvelle la session si le jeton d'accès est tombé, comme
  après un mot de passe changé (#1063) —, on va où l'on allait, ou au passage suivant.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import { auth as authApi } from '#lib/api/index.ts';
	import type { User } from '#lib/api/types.ts';
	import { setUser } from '#lib/stores/auth.ts';
	import { loadSiteConfig, getSiteNom } from '#lib/stores/pageConfig.ts';
	import { CHEMIN_CONNEXION, destinationApresConnexion, urlDeConnexion } from '#lib/redirection.ts';
	import { t } from '#lib/i18n/index.ts';

	export let titre: string;
	/**  Ce compte doit-il encore passer par ici ? Lu sur le compte servi. */
	export let doitPasser: (moi: User) => boolean;

	const _siteNom = getSiteNom();
	let pret = false;
	let deconnexionEnCours = false;

	onMount(async () => {
		loadSiteConfig();
		try {
			const moi = await authApi.me();
			setUser(moi);
			if (!doitPasser(moi)) {
				goto(destinationApresConnexion());
				return;
			}
			pret = true;
		} catch {
			window.location.assign(urlDeConnexion(destinationApresConnexion()));
		}
	});

	async function entrer() {
		setUser(await authApi.me());
		goto(destinationApresConnexion());
	}

	async function seDeconnecter() {
		if (deconnexionEnCours) return;
		deconnexionEnCours = true;
		await authApi.logout().catch(() => {});
		window.location.assign(CHEMIN_CONNEXION);
	}
</script>

<svelte:head><title>{titre} — {_siteNom}</title></svelte:head>

<div class="auth-page">
	<div class="auth-card card">
		<EnteteAuthentification sousTitre={titre} />

		{#if pret}
			<slot {entrer} />
			<div class="btn-wrapper">
				<button
					type="button"
					class="btn btn-outline"
					disabled={deconnexionEnCours}
					on:click={seDeconnecter}
				>
					{$t('Se déconnecter')}
				</button>
			</div>
		{/if}
	</div>
</div>

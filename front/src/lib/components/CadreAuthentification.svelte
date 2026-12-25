<!--
  Le CADRE d'un écran sans session dont le titre d'onglet et la phrase sous le nom de la
  résidence disent la même chose : titre de page, carte, en-tête (#3775). Les écrans qui
  les distinguent (connexion, page d'erreur, vérification d'adresse) composent le leur.
  L'inscription aussi : son formulaire long s'aligne en haut, dans une carte plus large.
-->
<script lang="ts">
	import EnteteAuthentification from '#lib/components/EnteteAuthentification.svelte';
	import { getSiteNom } from '#lib/stores/pageConfig.ts';

	export let titre: string;

	const _siteNom = getSiteNom();
</script>

<svelte:head><title>{titre} — {_siteNom}</title></svelte:head>

<div class="auth-page">
	<div class="auth-card card">
		<EnteteAuthentification sousTitre={titre} />

		<slot />
	</div>
</div>

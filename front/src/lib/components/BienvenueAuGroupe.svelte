<!--
  **Le message de bienvenue part aussi au groupe** (#4342) : la case des trois gestes où le
  conseil accueille un arrivant — validation d'un compte, « Accueil nouvel arrivant », Baux.

  Cochée d'avance, à la demande (29/12/2026, arbitrage n° 131) : le conseil confirme en
  validant, ou la décoche. C'est la seule case de canal qui parte cochée.
-->
<script lang="ts">
	import CanauxNotification from '#lib/components/CanauxNotification.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let whatsapp: boolean;
</script>

<CanauxNotification groupeSeul compact bind:whatsapp />
<p class="aide">
	{$t(
		'Message de bienvenue : le groupe lit le nom et le bâtiment, rien d’autre. Décochez si la personne ne veut pas y être annoncée.',
	)}
</p>

<style>
	.aide {
		margin-bottom: 0.75rem;
	}
</style>

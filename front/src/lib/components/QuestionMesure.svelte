<!--
  **La question posée à l'ouverture du site**, quand le serveur le dit (#4226, #4255) : pas à la
  première connexion, et une seule fois.

  La fermer n'est pas répondre : elle ne revient plus, les pages vues restent comptées sans le
  compte, et le choix reste ouvert au profil. Rien n'en est gardé sur l'appareil.
-->
<script lang="ts">
	import AccordMesure from '#lib/components/AccordMesure.svelte';
	import Modale from '#lib/components/Modale.svelte';
	import { fermerQuestionMesure } from '#lib/accord-mesure.ts';
	import TexteDroitsRgpd from '#lib/components/TexteDroitsRgpd.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let onFermer: () => void;

	function fermerSansRepondre() {
		fermerQuestionMesure();
		onFermer();
	}
</script>

<Modale titre={$t('Mesure d’audience')} on:fermer={fermerSansRepondre}>
	<div class="modal-body">
		<AccordMesure enBoite onRepondu={onFermer} />
		<!--  Après les deux réponses, qui doivent se voir à l'ouverture (#4255). -->
		<div class="droits">
			<TexteDroitsRgpd enBoite />
		</div>
	</div>
</Modale>

<style>
	.droits {
		margin-top: 0.25rem;
		padding-top: 0.75rem;
		border-top: 1px solid var(--color-border);
	}
</style>

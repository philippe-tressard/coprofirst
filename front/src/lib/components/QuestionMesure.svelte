<!--
  **La question posée à l'ouverture du site** tant que le compte n'y a pas répondu (#4226).

  La fermer n'est pas répondre : elle revient à l'ouverture suivante, et d'ici là les pages
  vues sont comptées sans le compte. Rien n'en est gardé sur l'appareil.
-->
<script lang="ts">
	import AccordMesure from '#lib/components/AccordMesure.svelte';
	import Modale from '#lib/components/Modale.svelte';
	import TexteDroitsRgpd from '#lib/components/TexteDroitsRgpd.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let onFermer: () => void;
</script>

<Modale titre={$t('Mesure d’audience')} on:fermer={onFermer}>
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

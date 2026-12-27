<!--
  **La question posée à l'ouverture du site** tant que le compte n'y a pas répondu (#4226).

  La fermer n'est pas répondre : elle revient à l'ouverture suivante, et d'ici là les pages
  vues sont comptées sans le compte. Rien n'en est gardé sur l'appareil.
-->
<script lang="ts">
	import AccordMesure from '#lib/components/AccordMesure.svelte';
	import Modale from '#lib/components/Modale.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let onFermer: () => void;
</script>

<Modale titre={$t('Mesure d’audience')} on:fermer={onFermer}>
	<div class="modal-body">
		<AccordMesure onRepondu={onFermer} />
		<p class="lien-politique">
			<a href="/politique-de-confidentialite" target="_blank" rel="noopener">
				{$t('Voir la politique complète')}
			</a>
		</p>
	</div>
</Modale>

<style>
	.lien-politique {
		margin: 0.75rem 0 0;
		font-size: var(--fs-sm);
	}
</style>

<!--
  **Le texte « Vos droits (RGPD) »**, écrit une fois (#4255) : au profil (`DroitsRgpd`), et
  sous la question de la mesure d'audience (`QuestionMesure`).
-->
<script lang="ts">
	import AvisTraduction from '#lib/components/AvisTraduction.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { t } from '#lib/i18n/index.ts';

	/** Dans une boîte : un titre sous le sien, et un lien qui ne la fait pas quitter. */
	export let enBoite = false;
</script>

<svelte:element this={enBoite ? 'h3' : 'h2'} class="titre-droits">
	{$t('Vos droits (RGPD)')}
</svelte:element>
<!--  Texte JURIDIQUE : le français et sa traduction sont acceptés au mot près (#4203).
      Retoucher l’un demande un nouvel accord ; la clé change alors, et `lint:catalogue`
      refuse la phrase sans sa traduction. -->
<p class="texte-droits">
	<PhraseBalisee
		phrase={$t(
			"Conformément au RGPD, vous pouvez exercer vos droits d'accès, de rectification, d'effacement, de limitation et d'opposition, et votre droit à la portabilité des données traitées avec votre consentement, en écrivant au responsable du traitement à l'adresse indiquée dans la {politique}. Votre accord pour publier un avis se retire à tout moment depuis l'onglet Avis. En cas de litige, vous pouvez saisir la CNIL.",
		)}
		liens={{
			politique: {
				href: '/politique-de-confidentialite',
				texte: $t('politique de confidentialité'),
				target: enBoite ? '_blank' : undefined,
				rel: enBoite ? 'noopener' : undefined,
			},
		}}
	/>
</p>
<AvisTraduction />

<style>
	.titre-droits {
		font-size: var(--fs-lg);
		font-weight: 600;
		margin-bottom: 0.5rem;
	}
	h3.titre-droits {
		font-size: var(--fs-md);
		margin-top: 0;
	}
	.texte-droits {
		font-size: var(--fs-sm);
		line-height: 1.55;
		color: var(--color-text-muted);
	}
	.texte-droits :global(a) {
		color: var(--color-primary);
	}
</style>

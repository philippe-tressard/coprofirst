<!--
  **Sous un texte juridique traduit : le français fait foi** (#4203, décision 3 de #3291).

  La phrase est celle que l'API sert sous une page légale traduite
  (`textes_legaux/publication`) ; `test_consequences_suppression_langue.py` les compare.
  Une interface française n'affiche rien : son texte est celui qui fait foi.
-->
<script lang="ts">
	import { LANGUE_SOURCE, langue, t } from '#lib/i18n/index.ts';
</script>

{#if $langue !== LANGUE_SOURCE}
	<p class="avis-traduction">
		{$t(
			'Cette traduction de courtoisie est donnée pour information : la version française fait foi.',
		)}
	</p>
{/if}

<style>
	.avis-traduction {
		margin: 0 0 0.5rem;
		font-size: var(--fs-sm);
		font-style: italic;
		color: var(--color-text-muted);
	}
</style>

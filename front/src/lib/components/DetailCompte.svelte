<!--
  **Ce qui suit le nom d'un compte** dans une recherche : ce qui le distingue d'un homonyme, et
  s'il attend son activation. Sans enveloppe : `ComptesTrouves` et `CompteRetenu` le rangent.
-->
<script lang="ts">
	export let detail: string;
	/** Ce que la pastille dit d'un compte pas encore activé ; vide : rien. */
	export let attente = '';
</script>

<span class="detail">{detail}</span>
{#if attente}
	<span class="badge badge-yellow en-attente">{attente}</span>
{/if}

<style>
	.detail {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.en-attente {
		font-size: var(--fs-2xs);
	}
</style>

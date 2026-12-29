<!--
  Le libellé d'une pastille de choix, où le disque ⚫ reste visible au thème sombre
  (« Annulé », #4311) : noir sur bleu nuit, il se confondait avec le fond.

  Le liseré est un JETON, transparent au clair : un composant n'écrit pas de règle
  sombre (`npm run lint:palette-sombre`). Employé par les deux rangées qui rendent un
  état avec son emoji, `WorkflowPastilles` et `ChoixPastilles`.
-->
<script lang="ts">
	const DISQUE = '⚫';
	export let label: string;
</script>

{#if label.startsWith(DISQUE)}<span class="disque-noir">{DISQUE}</span>{label.slice(
		DISQUE.length,
	)}{:else}{label}{/if}

<style>
	.disque-noir {
		filter: drop-shadow(0 0 1px var(--color-lisere-disque-noir))
			drop-shadow(0 0 0.5px var(--color-lisere-disque-noir));
	}
</style>

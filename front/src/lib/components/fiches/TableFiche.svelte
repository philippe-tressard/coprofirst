<!--
  **Un tableau d'une fiche du conseil** (#3780) : la phrase quand il n'y a rien, sinon le
  tableau qui défile dans sa carte (`.table-wrap`, `.table`) — ses en-têtes (slot `entetes`,
  des `<th>`) et ses lignes (slot par défaut, des `<tr>`). Les huit tableaux des fiches
  l'écrivaient chacun.
-->
<script lang="ts">
	export let vide: boolean;
	/** La phrase dite à la place du tableau vide, déjà traduite par l'appelant. */
	export let messageVide: string;
	/** Un second tableau dans la même section : un peu d'air au-dessus. */
	export let suite = false;
</script>

{#if vide}
	<p class="muted" class:suite>{messageVide}</p>
{:else}
	<div class="table-wrap" class:suite>
		<table class="table">
			<thead>
				<tr><slot name="entetes" /></tr>
			</thead>
			<tbody><slot /></tbody>
		</table>
	</div>
{/if}

<style>
	.suite {
		margin-top: 0.75rem;
	}
</style>

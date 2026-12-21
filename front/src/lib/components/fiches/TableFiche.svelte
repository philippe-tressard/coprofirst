<!--
  **Un tableau d'une fiche du conseil** (#3780) : la phrase quand il n'y a rien, sinon le
  tableau qui défile dans sa carte (`.table-wrap`, `.table`) — ses en-têtes (slot `entetes`,
  des `<th>`) et ses lignes (slot par défaut, des `<tr>`). Les huit tableaux des fiches
  l'écrivaient chacun.

  Une SOUS-SECTION (#3840) porte son `intitule` au-dessus du tableau comme de la phrase :
  une sous-section vide se montre, intitulé compris.
-->
<script lang="ts">
	export let vide: boolean;
	/** La phrase dite à la place du tableau vide, déjà traduite par l'appelant. */
	export let messageVide: string;
	/** Un second tableau dans la même section : un peu d'air au-dessus. */
	export let suite = false;
	/** L'intitulé d'une sous-section, déjà traduit — absent : le tableau seul. */
	export let intitule: string | undefined = undefined;
</script>

{#if intitule}
	<h4 class="intitule">{intitule}</h4>
{/if}
{#if vide}
	<p class="muted" class:suite={suite && !intitule}>{messageVide}</p>
{:else}
	<div class="table-wrap" class:suite={suite && !intitule}>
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
	/*  L'air vient de l'intitulé : le tableau ou la phrase le suit de près. */
	.intitule {
		margin: 1.25rem 0 0.4rem;
		font-size: var(--fs-base);
		font-weight: 600;
	}
</style>

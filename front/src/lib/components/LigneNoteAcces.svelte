<!--
  **Un texte sous la ligne d'un badge**, sur toute la largeur du tableau — le commentaire
  du conseil, ou la note pour l'occupant.

  ## Pourquoi ce composant (21/12/2026)

  La ligne du commentaire était écrite dans `TableParcAcces` (18/12/2026). La note pour
  l'occupant en demandait une seconde, dans ce tableau ET dans « Mes lots & accès »
  (`MesAcces`) : trois rendus du même bloc, que la ligne de téléphone (le texte collé au
  bord visible du cadre qui défile) aurait fait diverger au premier réglage.

  Le tableau qui l'emploie déclare son cadre en conteneur (`container-type: inline-size`) :
  c'est lui que `100cqi` mesure. La ligne qui la précède perd son filet (`suivie` sur
  elle, ou la règle de l'appelant pour la ligne du badge).
-->
<script lang="ts">
	/** Le nombre de colonnes du tableau : la cellule les prend toutes. */
	export let colonnes: number;
	/** Un émoji, dit muet au lecteur d'écran : le libellé porte le sens. */
	export let symbole: string;
	/** Ce qu'est le texte — lu par le lecteur d'écran, ou affiché si `libelleVisible`. */
	export let libelle: string;
	export let texte: string;
	export let libelleVisible = false;
	/** Une autre ligne de texte la suit : elle perd son filet. */
	export let suivie = false;
</script>

<tr class="ligne-note" class:ligne-note-suivie={suivie}>
	<td colspan={colonnes} class="ligne-note-cellule">
		<div class="ligne-note-texte">
			<span aria-hidden="true">{symbole}</span>
			{#if libelleVisible}
				<span class="ligne-note-libelle">{libelle}</span>
			{:else}
				<span class="sr-only">{libelle}</span>
			{/if}
			{texte}
		</div>
	</td>
</tr>

<style>
	/*  La classe que l'appelant vise au survol (`TableParcAcces`), pour éclairer la ligne
	    et son badge ensemble ; définie ici, où elle est posée. */
	.ligne-note {
		vertical-align: top;
	}
	.ligne-note-suivie > td {
		border-bottom: 0;
	}
	/*  `white-space: normal` : sur un téléphone, les cellules du tableau sont en
	    `nowrap` (`normes.css`) — le texte, lui, revient à la ligne. */
	.ligne-note-cellule {
		padding-top: 0;
		color: var(--color-text-muted);
		font-size: var(--fs-sm);
		white-space: normal;
		overflow-wrap: anywhere;
	}
	/*  Sur un téléphone, le tableau DÉFILE (`normes.css`) : la cellule prend sa largeur,
	    pas celle de l'écran. Le texte se tient à la largeur VISIBLE du cadre (`cqi`) et
	    reste collé à son bord gauche quand on fait défiler. */
	.ligne-note-texte {
		position: sticky;
		left: 0;
		max-width: calc(100cqi - 1.5rem);
	}
	.ligne-note-libelle {
		font-weight: 600;
	}
</style>

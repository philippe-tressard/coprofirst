<!--
  **Le téléphone et l'adresse d'une personne**, chacun en lien qui appelle ou écrit — rien
  de ce qui manque. Une écriture pour la personne extérieure d'un badge
  (`MentionPersonneExterieure`) et pour les personnes d'une fiche du conseil (#3780).
-->
<script lang="ts">
	export let telephone: string | null | undefined = undefined;
	export let courriel: string | null | undefined = undefined;
</script>

{#if telephone}
	<a href="tel:{telephone}">{telephone}</a>
{/if}
{#if courriel}
	<a href="mailto:{courriel}">{courriel}</a>
{/if}

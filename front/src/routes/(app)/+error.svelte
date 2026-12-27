<!--
  Un écran de l'espace connecté qui casse — chargement refusé, exception au rendu, code que ce
  navigateur ne lit pas — se dit À SA PLACE, et le menu reste (#4191, 27/12/2026).

  Sans ce fichier, l'erreur remontait à la racine : `+error.svelte` remplaçait TOUTE la page,
  menu compris, et une fonction en panne fermait l'accès aux autres.
-->
<script lang="ts">
	import CarteErreur from '#lib/components/CarteErreur.svelte';
</script>

<div class="erreur-ecran"><CarteErreur /></div>

<style>
	/*  La carte garde sa largeur de lecture, centrée dans la colonne de contenu. */
	.erreur-ecran {
		display: flex;
		justify-content: center;
		padding-block: 2rem;
	}
</style>

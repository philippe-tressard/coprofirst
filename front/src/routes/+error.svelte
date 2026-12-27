<!--
  La page d'erreur du site (#2304, 30/10/2026) — adresse inconnue, panne hors de l'espace
  connecté.

  Il n'y en avait aucune : SvelteKit rendait la sienne, « 404 » puis « Not
  Found », en anglais, sans carte ni chemin de retour.

  Elle prend le squelette des écrans d'authentification (`authentification.css`) :
  une adresse inconnue ne correspond à aucune route, donc à aucun squelette
  `(app)` — c'est la racine qui la rend, sans menu, connecté ou non. L'écran de l'espace
  connecté qui casse a la sienne, qui garde le menu : `(app)/+error.svelte`.
-->
<script lang="ts">
	import CarteErreur from '#lib/components/CarteErreur.svelte';
</script>

<div class="auth-page"><CarteErreur /></div>

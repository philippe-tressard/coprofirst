<!--
  Vignette carrée réutilisable (aperçu d'un contenu dans une liste).
  Pattern d'origine : cartes de la Communauté (petites annonces) — factorisé ici
  pour être partagé avec les Annonces Hall.

  Props :
    - src         : URL de l'image (vide : la case seule)
    - alt         : texte alternatif de l'image
    - size        : côté de la vignette en px
    - title       : infobulle
  Slot : contenu superposé (bouton de suppression, badge…)
-->
<script lang="ts">
	export let src: string | null = null;
	export let alt = '';
	export let size = 80;
	export let title = '';
</script>

<div class="vignette" class:vignette-empty={!src} style="--vignette-size:{size}px" {title}>
	<!-- Différé : un fichier protégé se retélécharge à chaque affichage (standards/15 §6). -->
	{#if src}<img {src} {alt} loading="lazy" decoding="async" />{/if}
	<slot />
</div>

<style>
	.vignette {
		position: relative;
		width: var(--vignette-size);
		height: var(--vignette-size);
		flex-shrink: 0;
		border-radius: var(--radius);
		overflow: hidden;
		border: 1px solid var(--color-border);
		background: var(--color-neutre-fond);
	}
	.vignette img {
		width: 100%;
		height: 100%;
		object-fit: cover;
	}
	.vignette-empty {
		display: flex;
		align-items: center;
		justify-content: center;
	}
</style>

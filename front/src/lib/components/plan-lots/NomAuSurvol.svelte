<!--
  Le nom complet d'un lot, au-dessus de sa forme (#3999) : au survol, au focus, ou au toucher — un
  `<title>` ne se montre jamais au doigt. Le dessin, lui, n'écrit que le numéro, assez gros pour
  se lire.

  Posé dans le conteneur du dessin, qui est en `position: relative` ; `x` et `y` sont le milieu du
  haut de la forme, en pixels de ce conteneur. Il ne sort jamais de sa largeur.
-->
<script lang="ts">
	export let nom: string;
	export let x: number;
	export let y: number;
	/** La largeur du conteneur, en pixels. */
	export let largeur: number;

	let sienne = 0;
	$: gauche = Math.max(0, Math.min(largeur - sienne, x - sienne / 2));
</script>

<span
	class="nom"
	bind:offsetWidth={sienne}
	style:left="{gauche}px"
	style:top="{y}px"
	aria-hidden="true"
>
	{nom}
</span>

<style>
	.nom {
		position: absolute;
		z-index: 1;
		width: max-content;
		max-width: 100%;
		padding: 0.3rem 0.6rem;
		transform: translateY(calc(-100% - 0.4rem));
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		background: var(--color-surface);
		box-shadow: var(--shadow);
		font-size: var(--fs-base);
		font-weight: 600;
		color: var(--color-text);
		pointer-events: none;
	}
</style>

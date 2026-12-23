<!--
  Ce qu'on voit de chaque côté d'un niveau — « Parc », « Boulevard » —, écrit autour du dessin
  (#3992). La lecture (`PlanNiveau`) et l'éditeur (`ToileEditeur`) le posent dans leur cadre,
  qui est en position relative et garde de la place sur ses bords.
-->
<script lang="ts">
	import type { OrientationsPlan } from '#lib/api/index.ts';

	export let orientations: OrientationsPlan;

	$: cotes = [
		{ cle: 'haut', texte: orientations.haut },
		{ cle: 'droite', texte: orientations.droite },
		{ cle: 'bas', texte: orientations.bas },
		{ cle: 'gauche', texte: orientations.gauche },
	].filter((c) => c.texte.trim());
</script>

{#each cotes as c (c.cle)}
	<span
		class="cote"
		class:haut={c.cle === 'haut'}
		class:droite={c.cle === 'droite'}
		class:bas={c.cle === 'bas'}
		class:gauche={c.cle === 'gauche'}
	>
		{c.texte}
	</span>
{/each}

<style>
	.cote {
		position: absolute;
		font-size: var(--fs-xs);
		color: var(--color-text-muted);
		white-space: nowrap;
		pointer-events: none;
	}
	.cote.haut {
		top: 0.15rem;
		left: 50%;
		transform: translateX(-50%);
	}
	.cote.bas {
		bottom: 0.15rem;
		left: 50%;
		transform: translateX(-50%);
	}
	.cote.gauche {
		left: 0.15rem;
		top: 50%;
		writing-mode: vertical-rl;
		transform: translateY(-50%) rotate(180deg);
	}
	.cote.droite {
		right: 0.15rem;
		top: 50%;
		writing-mode: vertical-rl;
		transform: translateY(-50%);
	}
</style>

<!--
  L'échelle d'un plan (#3992) : un trait d'une longueur ronde et son nombre de mètres. Elle suit
  ce qu'on voit (`vue`) : agrandie, elle change de longueur et reste sous le plan.

  SOUS le dessin, jamais dessus (#4022) : dans le coin du bas, elle couvrait le numéro d'une place
  de parking.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';
	import type { Vue } from '#lib/plan/zoom.ts';
	import { fmtNombre } from '#lib/utils.ts';

	export let vue: Vue;
	/** La place du dessin à l'écran, en pixels — nulle avant la première mesure. */
	export let largeur: number;
	export let hauteur: number;

	/** Les longueurs rondes, de la plus longue à la plus courte. */
	const LONGUEURS = [20, 10, 5, 2, 1];

	$: metre = Math.min(largeur / vue[2], hauteur / vue[3]);
	//  Le tiers de ce qu'on voit, au plus : le trait tient toujours sous le plan.
	$: barre = LONGUEURS.find((m) => m <= vue[2] / 3) ?? 1;
</script>

{#if metre > 0}
	<div class="echelle">
		<span class="trait" style:width="{barre * metre}px"></span>
		{$t('{n} m', { n: fmtNombre(barre) })}
	</div>
{/if}

<style>
	.echelle {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-size: var(--fs-xs);
		white-space: nowrap;
	}
	.trait {
		border-top: 2px solid var(--color-text);
	}
</style>

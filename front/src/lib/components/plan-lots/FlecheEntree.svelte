<!--
  Par où l'on entre dans le bâtiment (#3990) : une flèche, de dehors vers la porte du hall, et son
  nom à côté. Servie par l'API (`utils/plan/entrees`) à tous les niveaux du bâtiment.
-->
<svelte:options namespace="svg" />

<script lang="ts">
	export let depuis: [number, number];
	export let vers: [number, number];
	export let libelle: string;
	/** La taille du nom, en mètres. */
	export let taille: number;

	$: angle = (Math.atan2(vers[1] - depuis[1], vers[0] - depuis[0]) * 180) / Math.PI;
	$: longueur = Math.hypot(vers[0] - depuis[0], vers[1] - depuis[1]);
	//  Le nom reste droit : à droite d'une flèche verticale, au-dessus d'une flèche couchée.
	$: debout = Math.abs(vers[1] - depuis[1]) > Math.abs(vers[0] - depuis[0]);
	$: milieu = [(depuis[0] + vers[0]) / 2, (depuis[1] + vers[1]) / 2];
</script>

<g class="entree">
	<path
		transform="translate({depuis[0]} {depuis[1]}) rotate({angle})"
		d="M0 -0.18H{longueur - 0.7}V-0.5L{longueur - 0.1} 0L{longueur - 0.7} 0.5V0.18H0Z"
	/>
	<text
		x={milieu[0] + (debout ? 0.8 : 0)}
		y={milieu[1] - (debout ? 0 : 0.9)}
		text-anchor={debout ? 'start' : 'middle'}
		font-size={taille}
	>
		{libelle}
	</text>
</g>

<style>
	.entree {
		fill: var(--color-primary);
		pointer-events: none;
	}
	text {
		font-weight: 600;
		letter-spacing: 0;
		dominant-baseline: central;
	}
</style>

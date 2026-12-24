<!--
  Par où l'on entre dans le bâtiment (#3990) : une flèche, de dehors vers la porte du hall, et son
  nom à côté. Servie par l'API (`utils/plan/entrees`) à tous les niveaux du bâtiment. Aux autres
  niveaux que celui de la porte, elle est petite et grise : elle oriente, sans faire croire qu'on
  lit le rez-de-chaussée (demande du 24/12/2026, #3999).
-->
<svelte:options namespace="svg" />

<script lang="ts">
	export let depuis: [number, number];
	export let vers: [number, number];
	export let libelle: string;
	/** La taille du nom, en mètres. */
	export let taille: number;
	export let discrete = false;

	$: angle = (Math.atan2(vers[1] - depuis[1], vers[0] - depuis[0]) * 180) / Math.PI;
	$: longueur = Math.hypot(vers[0] - depuis[0], vers[1] - depuis[1]);
	$: trait = discrete ? 0.06 : 0.18;
	$: pointe = discrete ? 0.25 : 0.5;
	$: debut = discrete ? longueur * 0.35 : 0;
	$: bout = longueur - 0.1;
	$: col = bout - pointe * 1.2;
	//  Le nom reste droit : à droite d'une flèche verticale, au-dessus d'une flèche couchée.
	$: debout = Math.abs(vers[1] - depuis[1]) > Math.abs(vers[0] - depuis[0]);
	$: milieu = [(depuis[0] + vers[0]) / 2, (depuis[1] + vers[1]) / 2];
</script>

<g class="entree" class:discrete>
	<path
		transform="translate({depuis[0]} {depuis[1]}) rotate({angle})"
		d="M{debut} {-trait}H{col}V{-pointe}L{bout} 0L{col} {pointe}V{trait}H{debut}Z"
	/>
	<text
		x={milieu[0] + (debout ? pointe + 0.3 : 0)}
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
	.discrete {
		fill: var(--color-text-muted);
	}
	text {
		font-weight: 600;
		letter-spacing: 0;
		dominant-baseline: central;
	}
	.discrete text {
		font-weight: 400;
	}
</style>

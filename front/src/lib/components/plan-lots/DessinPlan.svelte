<!--
  Le dessin du plan des lots (#3930) : des polygones en mètres, posés dans un `viewBox` de
  `largeur × hauteur`. Les points arrivent PRÊTS À TRACER (`routers/plan.py`) : tournés, y vers
  le bas, cadrés — l'écran ne calcule rien, le site et les apps tracent les mêmes formes.

  Chaque forme dit sa `nature`, qui la teinte : une parcelle, un bâtiment rattaché, un contour
  qui ne l'est pas, une parcelle candidate ou choisie. Le dessin n'est qu'une illustration : ce
  qui se choisit se choisit dans une liste à côté, accessible au clavier.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';
	import type { FormePlan } from '#lib/plan-lots.ts';
	import { fmtNombre } from '#lib/utils.ts';

	export let largeur: number;
	export let hauteur: number;
	export let formes: FormePlan[] = [];
	/** Un point à marquer (l'adresse), à l'écran. */
	export let repere: [number, number] | null = null;
	/** La mention des sources, servie par l'API. */
	export let source = '';
	/** Ce que le dessin montre, pour un lecteur d'écran. */
	export let description: string;

	$: echelle = Math.max(largeur, hauteur) / 60;
	$: barre = largeur >= 40 ? 20 : 10;
</script>

<figure class="dessin-plan">
	<svg
		viewBox="0 0 {largeur} {hauteur}"
		role="img"
		aria-label={description}
		preserveAspectRatio="xMidYMid meet"
	>
		{#each formes as f (f.cle)}
			<polygon
				class="forme"
				class:parcelle={f.nature === 'parcelle'}
				class:batiment={f.nature === 'batiment'}
				class:libre={f.nature === 'libre'}
				class:candidate={f.nature === 'candidate'}
				class:choisie={f.nature === 'choisie'}
				class:surligne={f.surligne}
				points={f.points.map(([x, y]) => `${x},${y}`).join(' ')}
				vector-effect="non-scaling-stroke"
			/>
		{/each}
		{#each formes as f (f.cle)}
			{#if f.libelle && f.centre}
				<text class="libelle" x={f.centre[0]} y={f.centre[1]} font-size={echelle * 2.2}>
					{f.libelle}
				</text>
			{/if}
		{/each}
		{#if repere}
			<circle class="repere" cx={repere[0]} cy={repere[1]} r={echelle} />
		{/if}
		<g class="echelle" transform="translate({echelle * 2} {hauteur - echelle * 2})">
			<line x1="0" y1="0" x2={barre} y2="0" vector-effect="non-scaling-stroke" />
			<text x={barre / 2} y={-echelle * 0.8} font-size={echelle * 1.8}>
				{$t('{n} m', { n: fmtNombre(barre) })}
			</text>
		</g>
	</svg>
	{#if source}
		<figcaption class="muted">{source}</figcaption>
	{/if}
</figure>

<style>
	.dessin-plan {
		margin: 0;
	}
	svg {
		display: block;
		width: 100%;
		max-height: 70vh;
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
	}
	.forme {
		stroke-width: 1.5;
		stroke-linejoin: round;
	}
	.forme.parcelle {
		fill: none;
		stroke: var(--color-text-muted);
		stroke-dasharray: 6 4;
	}
	.forme.candidate {
		fill: var(--color-neutre-fond);
		stroke: var(--color-neutre-bordure);
	}
	.forme.choisie {
		fill: var(--color-info-fond);
		stroke: var(--color-info);
		stroke-width: 2.5;
	}
	.forme.batiment {
		fill: var(--color-primary-light);
		stroke: var(--color-primary);
	}
	.forme.libre {
		fill: var(--color-neutre-fond);
		stroke: var(--color-neutre-bordure);
	}
	.forme.surligne {
		fill: var(--color-warning-fond);
		stroke: var(--color-accent);
		stroke-width: 3;
	}
	.libelle {
		fill: var(--color-text);
		font-weight: 600;
		text-anchor: middle;
		dominant-baseline: middle;
	}
	.repere {
		fill: var(--color-danger);
	}
	.echelle line {
		stroke: var(--color-text);
		stroke-width: 2;
	}
	.echelle text {
		fill: var(--color-text);
		text-anchor: middle;
	}
	figcaption {
		margin-top: 0.35rem;
		font-size: var(--fs-xs);
	}
</style>

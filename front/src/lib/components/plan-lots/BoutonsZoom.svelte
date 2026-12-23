<!--  Agrandir, réduire, voir tout le plan : le chemin sans geste de la main (#3931). -->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';
	import { ZOOM_MAX, centreDe, zoomDe, zoomer, type Vue } from '#lib/plan/zoom.ts';

	export let vue: Vue;
	export let cadre: Vue;
	export let onVue: (vue: Vue) => void;

	$: zoom = zoomDe(vue, cadre);
	const agrandir = (facteur: number) => onVue(zoomer(vue, facteur, centreDe(vue), cadre));
</script>

<div class="zoom" role="group" aria-label={$t('Agrandir le plan')}>
	<button
		class="btn btn-outline btn-sm"
		aria-label={$t('Agrandir')}
		disabled={zoom >= ZOOM_MAX - 0.01}
		on:click={() => agrandir(1.6)}
	>
		+
	</button>
	<button
		class="btn btn-outline btn-sm"
		aria-label={$t('Réduire')}
		disabled={zoom <= 1.01}
		on:click={() => agrandir(1 / 1.6)}
	>
		−
	</button>
	<button class="btn btn-outline btn-sm" disabled={zoom <= 1.01} on:click={() => onVue(cadre)}>
		{$t('Tout voir')}
	</button>
</div>

<style>
	.zoom {
		display: flex;
		gap: 0.4rem;
	}
</style>

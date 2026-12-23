<!--
  Un niveau du plan des lots, en LECTURE (#3931, spec `plan-des-lots.md` §6) : les zones telles
  que l'administration les a dessinées, l'échelle, les orientations, la source.

  Toucher un lot l'allume et le nomme sous le dessin, avec le lien vers sa fiche : au téléphone,
  un doigt qui déplace le plan ne doit pas quitter l'écran. Le plan ne dit ni une personne, ni
  un tantième, ni une surface : il situe.

  `fiches` à faux — « Mes lots » (#3990) : rien ne se touche, aucune fiche n'est proposée. Les
  voisins y arrivent déjà muets de l'API (`utils/plan/mes_niveaux`) ; l'écran ne masque rien.
-->
<script lang="ts">
	import type { NiveauATracer, ZoneATracer } from '#lib/api/index.ts';
	import { lienDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { boiteDe } from '#lib/plan/formes.ts';
	import { gestesPlan } from '#lib/plan/gestes.ts';
	import { teinteDe } from '#lib/plan/teintes.ts';
	import { tracer } from '#lib/plan/trace.ts';
	import { enMetres, zoomDe, zoomer, type Vue } from '#lib/plan/zoom.ts';
	import BoutonsZoom from './BoutonsZoom.svelte';
	import CotesPlan from './CotesPlan.svelte';
	import EchellePlan from './EchellePlan.svelte';
	import FlecheEntree from './FlecheEntree.svelte';
	import PortesAllumees from './PortesAllumees.svelte';
	import ZoneTracee from './ZoneTracee.svelte';

	export let niveau: NiveauATracer;
	/** Les lots que l'adresse ou la recherche désigne. */
	export let allumes: Set<number>;
	/** Le lot à montrer de près (`?lot=`). */
	export let viser: number | null = null;
	/** Toucher un lot le nomme et propose sa fiche : l'espace du conseil et l'administration. */
	export let fiches = true;

	let vue: Vue = niveau.cadre;
	let choisie: ZoneATracer | null = null;
	/** La place du dessin à l'écran, en pixels. */
	let largeur = 0;
	let hauteur = 0;

	$: cadre = niveau.cadre;
	$: ouvrir(niveau, viser);
	$: zoome = zoomDe(vue, cadre) > 1.01;
	$: tailleMax = enMetres('libelle', cadre, largeur, hauteur);

	/** Un autre niveau s'ouvre en entier ; un lot demandé, d'assez près pour qu'on le lise. */
	function ouvrir(n: NiveauATracer, lotId: number | null) {
		choisie = (lotId !== null && n.zones.find((z) => z.lots.some((l) => l.id === lotId))) || null;
		vue = n.cadre;
		if (!choisie) return;
		const [x1, y1, x2, y2] = boiteDe(choisie.points);
		const facteur = Math.min(4, n.cadre[2] / (Math.max(x2 - x1, y2 - y1) * 6));
		if (facteur > 1) vue = zoomer(n.cadre, facteur, choisie.centre, n.cadre);
	}

	const estAllumee = (z: ZoneATracer, ids: Set<number>, c: ZoneATracer | null) =>
		z.id === c?.id || z.lots.some((l) => ids.has(l.id));
	$: portesAllumees = niveau.zones
		.filter((z) => estAllumee(z, allumes, choisie))
		.flatMap((z) => z.seuils);
	const nomDe = (z: ZoneATracer) => z.lots.map((l) => l.nom_du_lot).join(', ');

	function auClavier(e: KeyboardEvent, z: ZoneATracer) {
		if (e.key !== 'Enter' && e.key !== ' ') return;
		e.preventDefault();
		choisie = z;
	}
</script>

{#snippet trace(z: ZoneATracer)}
	<ZoneTracee
		points={z.points}
		teinte={z.teinte}
		libelle={z.libelle}
		centre={z.centre}
		seuils={z.seuils}
		{tailleMax}
		allume={estAllumee(z, allumes, choisie)}
	/>
{/snippet}

<figure class="niveau">
	<div class="card cadre">
		<CotesPlan orientations={niveau.orientations} />
		<div class="dessin" bind:clientWidth={largeur} bind:clientHeight={hauteur}>
			<svg
				class:zoome
				viewBox={vue.join(' ')}
				style:aspect-ratio="{cadre[2]} / {cadre[3]}"
				role={fiches ? 'group' : 'img'}
				aria-label={$t('Plan : {batiment}, {niveau}', {
					batiment: niveau.batiment,
					niveau: niveau.libelle,
				})}
				use:gestesPlan={{ vue, cadre, onVue: (v) => (vue = v) }}
			>
				{#each niveau.contours as c, i (i)}
					<polygon class="contour" points={tracer(c)} vector-effect="non-scaling-stroke" />
				{/each}
				{#each niveau.zones as z (z.id)}
					{#if fiches && z.lots.length}
						<g
							class="lot"
							role="button"
							tabindex="0"
							aria-label={nomDe(z)}
							aria-pressed={choisie?.id === z.id}
							on:click={() => (choisie = z)}
							on:keydown={(e) => auClavier(e, z)}
						>
							{@render trace(z)}
						</g>
					{:else}
						{@render trace(z)}
					{/if}
				{/each}
				<PortesAllumees seuils={portesAllumees} />
				{#each niveau.entrees as e, i (i)}
					<FlecheEntree depuis={e.depuis} vers={e.vers} libelle={e.libelle} taille={tailleMax} />
				{/each}
				<EchellePlan {vue} etendue={cadre[2]} taille={enMetres('echelle', vue, largeur, hauteur)} />
			</svg>
		</div>
	</div>

	<div class="sous-le-plan">
		<BoutonsZoom {vue} {cadre} onVue={(v) => (vue = v)} />
		{#if fiches}
			<p class="choisi" role="status">
				{#if choisie}
					{#each choisie.lots as l (l.id)}
						<a href={lienDeFiche('lot', l.id)}>{$t('Fiche : {lot}', { lot: l.nom_du_lot })}</a>
					{/each}
				{:else}
					<span class="muted">{$t('Touchez un lot pour le nommer et ouvrir sa fiche.')}</span>
				{/if}
			</p>
		{/if}
	</div>

	<ul class="legende">
		{#each niveau.legende as l (l.teinte)}
			{@const teinte = teinteDe(l.teinte)}
			<li>
				<span class="pastille" style:background={teinte.fond} style:border-color={teinte.trait}
				></span>{l.libelle}
			</li>
		{/each}
	</ul>
	<figcaption class="muted">
		{$t(
			'Plan indicatif, dessiné d’après les contours du cadastre et de la BD TOPO de l’IGN. Il situe les lots ; il ne vaut ni mesurage, ni titre.',
		)}
	</figcaption>
</figure>

<style>
	.niveau {
		margin: 0;
	}
	.cadre {
		position: relative;
		padding: 1.4rem;
		box-shadow: none;
	}
	svg {
		display: block;
		width: 100%;
		max-height: 70vh;
		/*  À sa taille d'origine, le plan laisse défiler la page ; agrandi, il suit le doigt. */
		touch-action: pan-y;
	}
	svg.zoome {
		touch-action: none;
		cursor: grab;
	}
	svg.zoome:active {
		cursor: grabbing;
	}
	.contour {
		fill: none;
		stroke: var(--color-text);
		stroke-width: 2.5;
		stroke-linejoin: round;
	}
	.lot {
		cursor: pointer;
	}
	/*  Un contour se mesurerait en mètres du plan, et couvrirait le voisin : le focus épaissit le
	    trait de la zone, qui ne suit pas le zoom. */
	.lot:focus {
		outline: none;
	}
	.lot:focus-visible :global(.zone) {
		stroke: var(--color-accent);
		stroke-width: 5;
	}
	.sous-le-plan {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 1rem;
		margin-top: 0.6rem;
	}
	.choisi {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 1rem;
		margin: 0;
		font-size: var(--fs-sm);
	}
	.legende {
		display: flex;
		flex-wrap: wrap;
		gap: 0.3rem 1rem;
		margin: 0.6rem 0 0;
		padding: 0;
		list-style: none;
		font-size: var(--fs-sm);
	}
	.legende li {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
	}
	.pastille {
		width: 0.9rem;
		height: 0.9rem;
		border: 1.5px solid;
		border-radius: 3px;
	}
	figcaption {
		margin-top: 0.5rem;
		font-size: var(--fs-xs);
	}
</style>

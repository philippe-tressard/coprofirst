<!--
  Un niveau du plan des lots, en LECTURE (#3931, spec `plan-des-lots.md` §6) : les zones telles
  que l'administration les a dessinées, l'échelle, les orientations, la source.

  Toucher un lot l'allume et le nomme sous le dessin, avec le lien vers sa fiche : au téléphone,
  un doigt qui déplace le plan ne doit pas quitter l'écran. Le plan ne dit ni une personne, ni
  un tantième, ni une surface : il situe.

  Une forme ne porte que le numéro de son lot ; survolée, touchée ou au focus, elle dit son nom
  complet (`NomAuSurvol`, #3999).

  `fiches` à faux — « Mes lots » (#3990) : aucune fiche n'est proposée. Les voisins y arrivent
  déjà muets de l'API (`utils/plan/mes_niveaux`) ; l'écran ne masque rien.
-->
<script lang="ts">
	import type { NiveauATracer, ZoneATracer } from '#lib/api/index.ts';
	import { lienDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { boiteDe } from '#lib/plan/formes.ts';
	import { gestesPlan } from '#lib/plan/gestes.ts';
	import { ecarter } from '#lib/plan/signes.ts';
	import { tailleLibelle, tracer } from '#lib/plan/trace.ts';
	import { enMetres, vueLisible, zoomDe, zoomer, type Vue } from '#lib/plan/zoom.ts';
	import { quandVisible } from '#lib/rendu-progressif.ts';
	import BoutonsZoom from './BoutonsZoom.svelte';
	import CotesPlan from './CotesPlan.svelte';
	import EchellePlan from './EchellePlan.svelte';
	import LegendePlan from './LegendePlan.svelte';
	import NomAuSurvol from './NomAuSurvol.svelte';
	import ReperesPlan from './ReperesPlan.svelte';
	import SigneTrace from './SigneTrace.svelte';
	import ZoneTracee from './ZoneTracee.svelte';

	export let niveau: NiveauATracer;
	/** Les lots que l'adresse ou la recherche désigne. */
	export let allumes: Set<number>;
	/** Le lot à montrer de près (`?lot=`). */
	export let viser: number | null = null;
	/** Toucher un lot le nomme et propose sa fiche : l'espace du conseil et l'administration. */
	export let fiches = true;

	let vue: Vue = niveau.cadre;
	let vu = false;
	let choisie: ZoneATracer | null = null;
	/** La place du dessin à l'écran, en pixels. */
	let largeur = 0;
	let hauteur = 0;
	let dessin: HTMLElement;
	/** Le lot dont le nom complet se lit, et où : le milieu du haut de sa forme. */
	let nomme: { nom: string; x: number; y: number } | null = null;

	$: cadre = niveau.cadre;
	$: ouvrir(niveau, viser);
	$: mesure = largeur > 0 && hauteur > 0;
	$: if (mesure && !fiches) approcher(niveau, allumes);
	$: zoome = zoomDe(vue, cadre) > 1.01;
	$: tailleMax = enMetres('libelle', cadre, largeur, hauteur);
	$: tailleDuSigne = enMetres('libelle', vue, largeur, hauteur);
	//  La pastille a la taille du signe pour diamètre (`SigneTrace`), et un liseré.
	$: signes = ecarter(niveau.signes, tailleDuSigne * 1.1);
	$: tailleDuMien = enMetres('mon_lot', cadre, largeur, hauteur);

	/** Un autre niveau s'ouvre en entier ; un lot demandé, d'assez près pour qu'on le lise. */
	function ouvrir(n: NiveauATracer, lotId: number | null) {
		choisie = (lotId !== null && n.zones.find((z) => z.lots.some((l) => l.id === lotId))) || null;
		vue = n.cadre;
		if (!choisie) return;
		const [x1, y1, x2, y2] = boiteDe(choisie.points);
		const facteur = Math.min(4, n.cadre[2] / (Math.max(x2 - x1, y2 - y1) * 6));
		if (facteur > 1) vue = zoomer(n.cadre, facteur, choisie.centre, n.cadre);
	}

	/** « Mes lots » : le plan s'ouvre en entier, sauf si le numéro de mon lot n'y était pas lisible.
	 *  La portion d'un bâtiment, elle, est déjà assez près : elle se montre toute (#4019). */
	function approcher(n: NiveauATracer, ids: Set<number>) {
		if (n.portions.length) return;
		const mien = n.zones.find((z) => z.lots.some((l) => ids.has(l.id)));
		if (!mien) return;
		const max = enMetres('mon_lot', n.cadre, largeur, hauteur);
		const { taille } = tailleLibelle(mien.points, mien.libelle, mien.centre, max);
		vue = vueLisible(n.cadre, mien.centre, taille, largeur, hauteur);
	}

	const estAllumee = (z: ZoneATracer, ids: Set<number>, c: ZoneATracer | null) =>
		z.id === c?.id || z.lots.some((l) => ids.has(l.id));
	$: allumees = niveau.zones.filter((z) => estAllumee(z, allumes, choisie));
	$: portesAllumees = allumees.flatMap((z) => z.seuils);
	const nomDe = (z: ZoneATracer) => z.lots.map((l) => l.nom_du_lot).join(', ');

	function nommer(e: Event, z: ZoneATracer) {
		const forme = (e.currentTarget as Element).getBoundingClientRect();
		const place = dessin.getBoundingClientRect();
		const x = forme.left + forme.width / 2 - place.left;
		//  Le plan agrandi peut couper la forme par le haut : le nom reste sur le dessin.
		nomme = { nom: nomDe(z), x, y: Math.max(0, forme.top - place.top) };
	}

	function choisir(e: Event, z: ZoneATracer) {
		nommer(e, z);
		if (fiches) choisie = z;
	}

	function auClavier(e: KeyboardEvent, z: ZoneATracer) {
		if (e.key !== 'Enter' && e.key !== ' ') return;
		e.preventDefault();
		choisir(e, z);
	}

	/** Le dessin bouge : le nom ne serait plus au-dessus de son lot. */
	function voir(v: Vue) {
		vue = v;
		nomme = null;
	}
</script>

<svelte:window on:click|capture={() => (nomme = null)} />

{#snippet trace(z: ZoneATracer)}
	<ZoneTracee
		points={z.points}
		teinte={z.teinte}
		libelle={z.libelle}
		centre={z.centre}
		seuils={z.seuils}
		tailleMax={!fiches && z.lots.length ? tailleDuMien : tailleMax}
		allume={estAllumee(z, allumes, choisie)}
	/>
{/snippet}

<figure class="niveau">
	<div class="card cadre">
		<CotesPlan orientations={niveau.orientations} />
		<div class="dessin" bind:this={dessin} bind:clientWidth={largeur} bind:clientHeight={hauteur}>
			<svg
				class:zoome
				class:mes-lots={!fiches}
				class:appel={vu && !fiches}
				viewBox={vue.join(' ')}
				style:aspect-ratio="{cadre[2]} / {cadre[3]}"
				role="group"
				aria-label={$t('Plan : {batiment}, {niveau}', {
					batiment: niveau.batiment,
					niveau: niveau.libelle,
				})}
				use:quandVisible={() => (vu = true)}
				use:gestesPlan={{ vue, cadre, onVue: voir }}
			>
				{#each niveau.contours as c, i (i)}
					<polygon class="contour" points={tracer(c)} vector-effect="non-scaling-stroke" />
				{/each}
				{#each niveau.zones as z (z.id)}
					{#if z.lots.length}
						<g
							class="lot"
							role="button"
							tabindex="0"
							aria-label={nomDe(z)}
							aria-pressed={fiches ? choisie?.id === z.id : undefined}
							on:click={(e) => choisir(e, z)}
							on:pointerenter={(e) => nommer(e, z)}
							on:pointerleave={() => (nomme = null)}
							on:focus={(e) => nommer(e, z)}
							on:blur={() => (nomme = null)}
							on:keydown={(e) => auClavier(e, z)}
						>
							{@render trace(z)}
						</g>
					{:else}
						{@render trace(z)}
					{/if}
				{/each}
				<!--  Les voisins, tracés après lui, mangeraient la moitié du contour d'un lot en valeur.  -->
				{#each allumees as z (z.id)}
					<polygon class="en-valeur" points={tracer(z.points)} vector-effect="non-scaling-stroke" />
				{/each}
				{#each signes as s, i (i)}
					<SigneTrace {...s} taille={tailleDuSigne} />
				{/each}
				<ReperesPlan seuils={portesAllumees} entrees={niveau.entrees} {tailleMax} />
			</svg>
			{#if nomme}<NomAuSurvol {...nomme} {largeur} />{/if}
		</div>
		<EchellePlan {vue} {largeur} {hauteur} />
	</div>

	<div class="sous-le-plan">
		<BoutonsZoom {vue} {cadre} onVue={voir} />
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

	<LegendePlan {niveau} />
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
	.dessin {
		position: relative;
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
	/*  « Mes lots » : l'or du lot bat trois fois quand le plan arrive sous les yeux, puis reste fixe
	    (demande du 24/12/2026, #3999). Jamais sans fin : cela dirait une attente. */
	@media (prefers-reduced-motion: no-preference) {
		.appel :global(.zone.allume) {
			animation: appel-du-lot 900ms ease-in-out 3;
		}
	}
	@keyframes appel-du-lot {
		50% {
			fill-opacity: 0;
		}
	}
	.en-valeur {
		fill: none;
		stroke: var(--color-text);
		stroke-width: 3.5;
		stroke-linejoin: round;
		pointer-events: none;
	}
	/*  « Mes lots » : l'aplat d'or qui bat suffit à le trouver ; un trait épais mangerait une place de
	    parking (demande du 24/12/2026, #3999). */
	.mes-lots .en-valeur,
	.mes-lots :global(.zone.allume) {
		stroke-width: 1.5;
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
	figcaption {
		margin-top: 0.5rem;
		font-size: var(--fs-xs);
	}
</style>

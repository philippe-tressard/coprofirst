<!--
  La toile de l'éditeur du plan (#3931) : les gestes de la souris sur un niveau. Elle ne garde
  que le geste EN COURS ; le dessin appartient à `EditeurNiveau`, qui le reçoit terminé
  (`onChanger`) et en tient l'historique.

  - les bords et les sommets s'aimantent aux autres formes, sinon à la grille de 10 cm ; Alt
    suspend l'aimant ;
  - un rectangle s'étire par ses poignées ; une forme libre se règle sommet par sommet, et le
    milieu d'un côté en ajoute un ;
  - le contour du niveau se choisit par son TRAIT : son intérieur est celui des zones ;
  - le fond, avec « Choisir », déplace le plan agrandi.

  Tout ce qui se fait ici se fait aussi au clavier, dans `PanneauZone`.
-->
<script lang="ts">
	import { onDestroy } from 'svelte';
	import { poserEchap } from '#lib/couche.ts';
	import type { NatureSigne, NiveauPlan, OrientationsPlan } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import {
		COTE_MIN,
		aimanter,
		boiteDe,
		bougerSommet,
		decalageAimante,
		deplacerForme,
		estRectangle,
		estZone,
		etirer,
		formeNeuve,
		rectangle,
		reperesDe,
		signeNeuf,
		type Boite,
		type Forme,
		type Point,
	} from '#lib/plan/formes.ts';
	import { gestesPlan } from '#lib/plan/gestes.ts';
	import { basculerPorte, couperEn, type Outil } from '#lib/plan/outils.ts';
	import { interieurDe, seuilDe, tracer } from '#lib/plan/trace.ts';
	import { enMetres, surLeDessin, type Vue } from '#lib/plan/zoom.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import CotesPlan from './CotesPlan.svelte';
	import EchellePlan from './EchellePlan.svelte';
	import ReperesPlan from './ReperesPlan.svelte';
	import SigneTrace from './SigneTrace.svelte';
	import ZoneTracee from './ZoneTracee.svelte';

	export let formes: Forme[];
	export let cadre: Vue;
	export let vue: Vue;
	export let outil: Outil;
	/** Un aperçu : le plan se déplace et s'agrandit, rien ne s'y choisit ni ne s'y dessine. */
	export let fige = false;
	/** La nature d'un rectangle neuf. */
	export let nature: Forme['nature'];
	/** Le signe à poser. */
	export let signe: NatureSigne;
	export let choisie: number | null;
	/** La forme choisie se règle-t-elle sommet par sommet ? */
	export let libre: boolean;
	/** Les zones d'une alerte ouverte, à montrer. */
	export let montrees: Set<number>;
	export let habiller: (f: Forme) => { nom: string; libelle: string; teinte: string };
	/** Ce qu'on voit de chaque côté, et par où l'on entre : comme en lecture. */
	export let orientations: OrientationsPlan;
	export let entrees: NiveauPlan['entrees'];
	export let onVue: (vue: Vue) => void;
	export let onChoisir: (cle: number | null) => void;
	export let onChanger: (formes: Forme[], choisie: number | null) => void;

	/** À l'écran : la distance d'aimantation, et le tremblement d'un clic. */
	const AIMANT_PX = 9;
	const SEUIL_PX = 4;
	const POIGNEES: [-1 | 0 | 1, -1 | 0 | 1][] = [
		[-1, -1],
		[0, -1],
		[1, -1],
		[1, 0],
		[1, 1],
		[0, 1],
		[-1, 1],
		[-1, 0],
	];

	type Geste =
		| { type: 'dessin'; depart: Point }
		| { type: 'deplacer'; forme: Forme }
		| { type: 'etirer'; forme: Forme; ax: number; ay: number }
		| { type: 'sommet'; forme: Forme; i: number };

	let svg: SVGSVGElement;
	let largeur = 0;
	let hauteur = 0;
	/** Le geste en cours, et l'appui d'où il part. */
	let geste: (Geste & { appui: Point; x: number; y: number; bouge: boolean }) | null = null;
	let retirerEchap = () => {};
	let apercu: Forme | null = null;
	onDestroy(() => retirerEchap());

	//  Une poignée garde sa taille à l'écran quel que soit le zoom.
	$: parMetre = largeur && hauteur ? Math.min(largeur / vue[2], hauteur / vue[3]) : 20;
	$: rayon = 5 / parMetre;
	$: tailleMax = enMetres('libelle', cadre, largeur, hauteur);
	$: affichees = !apercu
		? formes
		: formes.some((f) => f.cle === apercu?.cle)
			? formes.map((f) => (f.cle === apercu?.cle ? apercu : f))
			: [...formes, apercu];
	$: contours = affichees.filter((f) => f.nature === 'contour');
	$: zones = affichees.filter(estZone);
	$: signes = affichees.filter((f) => f.nature === 'signe');
	$: active = affichees.find((f) => f.cle === choisie) ?? null;
	$: parSommets = !!active && (libre || !estRectangle(active.points));
	$: boite = active && active.nature !== 'signe' ? boiteDe(active.points) : null;
	$: portesActives =
		active && estZone(active) ? active.portes.map((p) => seuilDe(p, active.points)) : [];
	$: mesuree = apercu && apercu.nature !== 'signe' ? boiteDe(apercu.points) : boite;

	const milieuDe = (points: [number, number][], i: number): Point => {
		const [a, b] = [points[i], points[(i + 1) % points.length]];
		return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
	};

	function appuyer(e: PointerEvent) {
		if (e.button !== 0 || fige) return;
		const { point, echelle } = surLeDessin(svg, e.clientX, e.clientY);
		const tolerance = AIMANT_PX / echelle;
		const reperes = reperesDe(formes, null);
		if (outil === 'couper-v' || outil === 'couper-h') {
			const axe = outil === 'couper-v' ? 0 : 1;
			const r = couperEn(point, axe, formes, choisie, reperes, tolerance);
			if (r) onChanger(r.formes, r.choisie);
			return;
		}
		if (outil === 'porte') {
			const r = basculerPorte(point, formes, choisie, tolerance * 1.5);
			if (r) onChanger(r.formes, r.choisie);
			return;
		}
		if (outil === 'signe') {
			const neuf = signeNeuf(signe, point);
			onChanger([...formes, neuf], neuf.cle);
			return;
		}
		if (outil === 'rectangle') {
			commencer(e, point, {
				type: 'dessin',
				depart: [
					aimanter(point[0], reperes.x, tolerance),
					aimanter(point[1], reperes.y, tolerance),
				],
			});
			return;
		}
		const prise = (e.target as Element).closest<SVGElement>('[data-prise]')?.dataset ?? {};
		if (active && prise.prise === 'poignee') {
			const [ax, ay] = POIGNEES[Number(prise.i)];
			commencer(e, point, { type: 'etirer', forme: active, ax, ay });
		} else if (active && prise.prise === 'sommet') {
			commencer(e, point, { type: 'sommet', forme: active, i: Number(prise.i) });
		} else if (active && prise.prise === 'milieu') {
			const i = Number(prise.i) + 1;
			const points = [...active.points];
			points.splice(i, 0, milieuDe(active.points, i - 1));
			commencer(e, point, { type: 'sommet', forme: { ...active, points }, i });
		} else if (prise.prise === 'forme') {
			const forme = formes.find((f) => f.cle === Number(prise.i));
			if (!forme) return;
			onChoisir(forme.cle);
			if (forme.nature !== 'contour') commencer(e, point, { type: 'deplacer', forme });
		} else {
			onChoisir(null);
		}
	}

	function commencer(e: PointerEvent, point: Point, g: Geste) {
		geste = { ...g, appui: point, x: e.clientX, y: e.clientY, bouge: false };
		retirerEchap = poserEchap(abandonner);
		svg.setPointerCapture(e.pointerId);
	}

	function bouger(e: PointerEvent) {
		if (!geste) return;
		if (!geste.bouge && Math.hypot(e.clientX - geste.x, e.clientY - geste.y) < SEUIL_PX) return;
		geste.bouge = true;
		const { point, echelle } = surLeDessin(svg, e.clientX, e.clientY);
		apercu = suivre(geste, geste.appui, point, e.altKey ? 0 : AIMANT_PX / echelle) ?? apercu;
	}

	function suivre(g: Geste, depart: Point, p: Point, tolerance: number): Forme | null {
		if (g.type === 'dessin') {
			const { x, y } = reperesDe(formes, null);
			const coin: Point = [aimanter(p[0], x, tolerance), aimanter(p[1], y, tolerance)];
			const assez = coin.every((v, k) => Math.abs(v - g.depart[k]) >= COTE_MIN);
			if (!assez) return null;
			const points = rectangle([...g.depart, ...coin]);
			return apercu ? { ...apercu, points } : formeNeuve(nature, points);
		}
		const { x, y } = reperesDe(formes, g.forme.cle);
		if (g.type === 'sommet') {
			//  Ses propres sommets aimantent aussi : c'est ce qui garde un « L » d'équerre.
			const autres = g.forme.points.filter((_, k) => k !== g.i);
			return bougerSommet(g.forme, g.i, [
				aimanter(p[0], [...x, ...autres.map((q) => q[0])], tolerance),
				aimanter(p[1], [...y, ...autres.map((q) => q[1])], tolerance),
			]);
		}
		const b = boiteDe(g.forme.points);
		if (g.type === 'deplacer') {
			return deplacerForme(
				g.forme,
				decalageAimante([b[0], b[2]], p[0] - depart[0], x, tolerance),
				decalageAimante([b[1], b[3]], p[1] - depart[1], y, tolerance),
			);
		}
		const cible: Boite = [...b];
		if (g.ax) cible[g.ax < 0 ? 0 : 2] = aimanter(p[0], x, tolerance);
		if (g.ay) cible[g.ay < 0 ? 1 : 3] = aimanter(p[1], y, tolerance);
		return etirer(g.forme, cible);
	}

	function lacher() {
		if (apercu) onChanger(affichees, apercu.cle);
		abandonner();
	}

	function abandonner() {
		retirerEchap();
		geste = null;
		apercu = null;
	}

	/** Le fond déplace le plan ; une forme et ses prises gardent leur geste. */
	const deplaceLePlan = (e: PointerEvent) =>
		fige ||
		e.button === 1 ||
		(outil === 'choisir' && !(e.target as Element).closest('[data-prise]')) ||
		(e.pointerType === 'touch' && !e.isPrimary);
</script>

<div class="card toile" bind:clientWidth={largeur} bind:clientHeight={hauteur}>
	<CotesPlan {orientations} />
	<!--  Un dessin à la souris : le même travail se fait au clavier dans le panneau, qui liste les
	      zones et leurs mesures. Le SVG n'est donc pas un arrêt de tabulation. -->
	<svg
		bind:this={svg}
		viewBox={vue.join(' ')}
		class:dessine={outil !== 'choisir'}
		class:fige
		role="img"
		aria-label={$t('Le niveau en cours de dessin. Les zones se règlent aussi dans la liste.')}
		use:gestesPlan={{ vue, cadre, onVue, deplace: deplaceLePlan }}
		on:pointerdown={appuyer}
		on:pointermove={bouger}
		on:pointerup={lacher}
		on:pointercancel={abandonner}
	>
		{#each contours as f (f.cle)}
			<polygon class="fond" points={tracer(f.points)} />
		{/each}
		{#each zones as f (f.cle)}
			{@const habit = habiller(f)}
			<g data-prise="forme" data-i={f.cle} class="prenable">
				<ZoneTracee
					points={f.points}
					teinte={habit.teinte}
					libelle={habit.libelle}
					centre={interieurDe(f.points, habit.libelle)}
					seuils={f.portes.map((p) => seuilDe(p, f.points))}
					{tailleMax}
					allume={f.cle === choisie || (f.id !== null && montrees.has(f.id))}
				/>
			</g>
		{/each}
		{#each contours as f (f.cle)}
			<g data-prise="forme" data-i={f.cle} class="prenable">
				<polygon class="contour-prise" points={tracer(f.points)} />
				<polygon
					class="contour"
					class:choisi={f.cle === choisie}
					points={tracer(f.points)}
					vector-effect="non-scaling-stroke"
				/>
			</g>
		{/each}
		{#each signes as f (f.cle)}
			{@const habit = habiller(f)}
			{#if f.signe}
				<g data-prise="forme" data-i={f.cle} class="prenable">
					<SigneTrace
						nature={f.signe}
						point={f.points[0]}
						angle={f.angle}
						libelle={habit.nom}
						texte={habit.libelle}
						taille={enMetres('libelle', vue, largeur, hauteur)}
						allume={f.cle === choisie}
					/>
				</g>
			{/if}
		{/each}
		<ReperesPlan seuils={portesActives} {entrees} {tailleMax} />
		{#if active && active.nature !== 'signe' && outil === 'choisir'}
			{#if parSommets}
				{#each active.points as _, i (i)}
					{@const m = milieuDe(active.points, i)}
					<circle
						class="milieu"
						data-prise="milieu"
						data-i={i}
						cx={m[0]}
						cy={m[1]}
						r={rayon * 0.8}
						vector-effect="non-scaling-stroke"
					/>
				{/each}
				{#each active.points as p, i (i)}
					<circle
						class="poignee"
						data-prise="sommet"
						data-i={i}
						cx={p[0]}
						cy={p[1]}
						r={rayon * 1.2}
						vector-effect="non-scaling-stroke"
					/>
				{/each}
			{:else if boite}
				{#each POIGNEES as [ax, ay], i (i)}
					<rect
						class="poignee"
						data-prise="poignee"
						data-i={i}
						x={(boite[0] + boite[2]) / 2 + (ax * (boite[2] - boite[0])) / 2 - rayon}
						y={(boite[1] + boite[3]) / 2 + (ay * (boite[3] - boite[1])) / 2 - rayon}
						width={rayon * 2}
						height={rayon * 2}
						vector-effect="non-scaling-stroke"
					/>
				{/each}
			{/if}
		{/if}
	</svg>
</div>
<EchellePlan {vue} {largeur} {hauteur} />
<p class="mesure muted">
	{#if mesuree}
		{$t('{largeur} × {hauteur} m', {
			largeur: fmtNombre(Math.round((mesuree[2] - mesuree[0]) * 100) / 100),
			hauteur: fmtNombre(Math.round((mesuree[3] - mesuree[1]) * 100) / 100),
		})}
	{:else}
		&nbsp;
	{/if}
</p>

<style>
	.toile {
		position: relative;
		height: 65vh;
		min-height: 22rem;
		padding: 0;
		box-shadow: none;
	}
	svg {
		display: block;
		width: 100%;
		height: 100%;
		touch-action: none;
	}
	svg.dessine {
		cursor: crosshair;
	}
	.prenable {
		cursor: move;
	}
	.dessine .prenable {
		cursor: crosshair;
	}
	.fige .prenable {
		cursor: inherit;
	}
	.fond {
		fill: var(--color-bg);
	}
	.contour {
		fill: none;
		stroke: var(--color-text);
		stroke-width: 2.5;
		pointer-events: none;
	}
	.contour.choisi {
		stroke: var(--color-accent);
		stroke-width: 3.5;
	}
	/*  Le trait du contour est fin : on le prend à 30 cm près. */
	.contour-prise {
		fill: none;
		stroke: transparent;
		stroke-width: 0.6;
		pointer-events: stroke;
	}
	.poignee {
		fill: var(--color-sur-plein);
		stroke: var(--color-accent);
		stroke-width: 2;
		cursor: pointer;
	}
	.milieu {
		fill: var(--color-accent);
		opacity: 0.55;
		cursor: copy;
	}
	.mesure {
		margin: 0.3rem 0 0;
		font-size: var(--fs-sm);
		font-variant-numeric: tabular-nums;
	}
</style>

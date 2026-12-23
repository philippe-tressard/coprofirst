//  Déplacer et agrandir un plan (#3931) : au doigt, à la souris, au pavé tactile. La lecture et
//  l'éditeur l'emploient ; les règles du cadre sont dans `zoom.ts`.
//
//  - un doigt ou la souris déplace le plan AGRANDI ; à sa taille d'origine, il laisse défiler la
//    page (`touch-action`, posé par le composant) ;
//  - deux doigts agrandissent autour de leur milieu, qui reste sous eux ;
//  - Ctrl (ou ⌘) + molette agrandit : c'est aussi ce qu'envoie un pincement au pavé tactile. La
//    molette seule fait défiler la page.
//  - un déplacement n'est pas un clic : la zone sous le doigt ne s'ouvre pas.
import { deplacer, surLeDessin, zoomer, type Vue } from './zoom.ts';

export interface OptionsGestes {
	vue: Vue;
	cadre: Vue;
	onVue: (vue: Vue) => void;
	/** Ce geste déplace-t-il le plan ? L'éditeur garde pour lui ceux qui dessinent. */
	deplace?: (e: PointerEvent) => boolean;
}

/** En deçà, c'est un clic qui tremble. */
const SEUIL_PX = 5;

export function gestesPlan(svg: SVGSVGElement, options: OptionsGestes) {
	let o = options;
	const doigts = new Map<number, [number, number]>();
	let parti = false;
	let depart: [number, number] = [0, 0];

	const milieu = (): [number, number] => {
		const p = [...doigts.values()];
		return [p.reduce((s, q) => s + q[0], 0) / p.length, p.reduce((s, q) => s + q[1], 0) / p.length];
	};
	const ecart = (): number => {
		const [a, b] = [...doigts.values()];
		return Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1]));
	};

	function appuyer(e: PointerEvent) {
		if (o.deplace && !o.deplace(e)) return;
		if (e.pointerType === 'mouse' && e.button > 1) return;
		doigts.set(e.pointerId, [e.clientX, e.clientY]);
		if (doigts.size === 1) {
			parti = false;
			depart = [e.clientX, e.clientY];
		}
	}

	function bouger(e: PointerEvent) {
		if (!doigts.has(e.pointerId)) return;
		const avant = milieu();
		const ecartAvant = doigts.size === 2 ? ecart() : 0;
		doigts.set(e.pointerId, [e.clientX, e.clientY]);
		if (!parti) {
			if (Math.hypot(e.clientX - depart[0], e.clientY - depart[1]) < SEUIL_PX) return;
			parti = true;
			for (const id of doigts.keys()) svg.setPointerCapture(id);
		}
		const apres = milieu();
		const { point, echelle } = surLeDessin(svg, avant[0], avant[1]);
		const agrandie =
			doigts.size === 2 ? zoomer(o.vue, ecart() / ecartAvant, point, o.cadre) : o.vue;
		//  Le facteur RÉEL : `zoomer` borne, et l'échelle suit.
		const k = echelle * (o.vue[2] / agrandie[2]);
		o.onVue(deplacer(agrandie, (avant[0] - apres[0]) / k, (avant[1] - apres[1]) / k, o.cadre));
	}

	function lacher(e: PointerEvent) {
		doigts.delete(e.pointerId);
	}

	/** Le clic qui suit un déplacement ne compte pas. */
	function filtrer(e: MouseEvent) {
		if (!parti) return;
		parti = false;
		e.stopPropagation();
		e.preventDefault();
	}

	function rouler(e: WheelEvent) {
		if (!e.ctrlKey && !e.metaKey) return;
		e.preventDefault();
		const { point } = surLeDessin(svg, e.clientX, e.clientY);
		o.onVue(zoomer(o.vue, Math.exp(-e.deltaY * 0.01), point, o.cadre));
	}

	const ecouteurs = new AbortController();
	const { signal } = ecouteurs;
	svg.addEventListener('pointerdown', appuyer, { signal });
	svg.addEventListener('pointermove', bouger, { signal });
	svg.addEventListener('pointerup', lacher, { signal });
	svg.addEventListener('pointercancel', lacher, { signal });
	svg.addEventListener('click', filtrer, { signal, capture: true });
	svg.addEventListener('wheel', rouler, { signal, passive: false });

	return {
		update: (suivantes: OptionsGestes) => (o = suivantes),
		destroy: () => ecouteurs.abort(),
	};
}

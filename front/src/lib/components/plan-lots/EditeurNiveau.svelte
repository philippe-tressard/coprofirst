<!--
  L'éditeur d'un niveau du plan des lots (#3931, spec `plan-des-lots.md`) — ordinateur seulement.

  Le dessin vit ici, avec son historique ; la toile (`ToileEditeur`) y porte les gestes de la
  souris, le panneau (`PanneauZone`) les mêmes au clavier. Rien ne part avant « Enregistrer » :
  le niveau s'enregistre EN ENTIER, avec la révision lue. Si quelqu'un d'autre a enregistré
  entre-temps, le serveur refuse et le dit ; « Relire le niveau » reprend sa version.

  Clavier : flèches (10 cm, 1 m avec Maj), Suppr, Ctrl+Z et Ctrl+Maj+Z, Échap.
-->
<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { beforeNavigate, goto } from '$app/navigation';
	import {
		plan as planApi,
		type AtelierNiveau,
		type NatureZone,
		type NiveauPlan,
		type NiveauResume,
	} from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { poserEchap } from '#lib/couche.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import {
		PAS,
		boiteDe,
		cleNeuve,
		deplacerForme,
		formesDuNiveau,
		niveauSaisi,
		type Forme,
	} from '#lib/plan/formes.ts';
	import { annuler, avancer, historiqueDe, retablir } from '#lib/plan/historique.ts';
	import { outilsDe, type Outil } from '#lib/plan/outils.ts';
	import { abandonConfirme } from '#lib/plan/quitter.ts';
	import { teinteDuLot } from '#lib/plan/teintes.ts';
	import type { Vue } from '#lib/plan/zoom.ts';
	import BoutonsZoom from './BoutonsZoom.svelte';
	import PanneauDecoupage from './PanneauDecoupage.svelte';
	import PanneauZone from './PanneauZone.svelte';
	import ToileEditeur from './ToileEditeur.svelte';

	export let atelier: AtelierNiveau;
	/** Les zones d'une alerte qu'on vient d'ouvrir. */
	export let montrees: Set<number>;
	/** Des changements attendent d'être enregistrés — lu par l'atelier avant de changer de niveau. */
	export let modifie = false;
	export let onEnregistre: (niveau: NiveauResume) => void;
	export let onRelire: () => void;

	/** Autour du bâtiment : de quoi dessiner un balcon, une rampe. */
	const MARGE = 4;

	let niveau: NiveauPlan = atelier.niveau;
	let histo = historiqueDe(formesDuNiveau(niveau));
	let orientations = { ...niveau.orientations };
	let outil = 'choisir';
	let nature: NatureZone = 'lot';
	let choisie: number | null = null;
	let libre = false;
	let enCours = false;
	let vue: Vue = cadreDe(niveau);
	/** On range les lots d'un découpage proposé : le plan en montre l'aperçu, et rien n'y change. */
	let decoupage = false;
	let apercu: Forme[] | null = null;
	let boutonDecoupage: HTMLElement;
	let reference = signature(histo.present, orientations);

	$: formes = histo.present;
	$: cadre = cadreDe(niveau);
	$: outils = outilsDe($t);
	$: aide = outils.find((o) => o.val === outil)?.aide ?? '';
	$: active = formes.find((f) => f.cle === choisie) ?? null;
	$: zones = formes.filter((f) => f.nature !== 'contour');
	$: poses = new Set(formes.flatMap((f) => f.lot_ids));
	$: modifie = signature(formes, orientations) !== reference;
	$: numeros = new Map(atelier.lots.map((l) => [l.id, l]));
	$: natures = new Map<string, (typeof atelier.natures)[number]>(
		atelier.natures.map((n) => [n.code, n]),
	);
	$: origine = origineDe(formes);
	$: habiller = (f: Forme) => {
		const lots = f.lot_ids.flatMap((id) => numeros.get(id) ?? []);
		const nature = natures.get(f.nature);
		return {
			nom: nature?.libelle ?? $t('Contour du niveau'),
			libelle:
				f.nature === 'lot'
					? lots.map((l) => l.numero).join(' · ') || '?'
					: (nature?.sur_le_dessin ?? ''),
			teinte: f.nature === 'lot' ? teinteDuLot(lots[0]?.nature, f.portes.length) : f.nature,
		};
	};
	$: cotes = [
		{ cle: 'haut', label: $t('En haut') },
		{ cle: 'droite', label: $t('À droite') },
		{ cle: 'bas', label: $t('En bas') },
		{ cle: 'gauche', label: $t('À gauche') },
	] as const;

	function cadreDe(n: NiveauPlan): Vue {
		const [x, y, l, h] = n.cadre;
		return [x - MARGE, y - MARGE, l + 2 * MARGE, h + 2 * MARGE];
	}

	function origineDe(f: Forme[]): [number, number] {
		const b = boiteDe(f.filter((c) => c.nature === 'contour').flatMap((c) => c.points));
		return Number.isFinite(b[0]) ? [b[0], b[1]] : [0, 0];
	}

	function signature(f: Forme[], o: typeof orientations): string {
		return JSON.stringify(niveauSaisi(f, 0, o));
	}

	function changer(suivantes: Forme[], cle: number | null = choisie) {
		histo = avancer(histo, suivantes);
		choisir(cle);
	}

	function choisir(cle: number | null) {
		if (cle !== choisie) libre = false;
		choisie = cle;
	}

	const remplacer = (f: Forme) => changer(formes.map((g) => (g.cle === f.cle ? f : g)));

	function retirer() {
		if (!active) return;
		if (active.nature === 'contour' && formes.length - zones.length === 1) {
			toast('error', $t('Un niveau garde au moins un contour.'));
			return;
		}
		changer(
			formes.filter((f) => f.cle !== choisie),
			null,
		);
	}

	function dupliquer() {
		if (!active) return;
		const copie = { ...deplacerForme(active, 1, 1), cle: cleNeuve(), id: null, lot_ids: [] };
		changer([...formes, copie], copie.cle);
	}

	function parcourir(pas: typeof annuler) {
		histo = pas(histo);
		if (!histo.present.some((f) => f.cle === choisie)) choisie = null;
	}

	function ouvrirDecoupage() {
		choisir(null);
		outil = 'choisir';
		decoupage = true;
	}

	async function fermerDecoupage() {
		decoupage = false;
		apercu = null;
		await tick();
		boutonDecoupage?.focus();
	}

	function garderDecoupage(suivantes: Forme[]) {
		changer(suivantes, null);
		fermerDecoupage();
	}

	function auClavier(e: KeyboardEvent) {
		if (decoupage) return;
		const cible = e.target as HTMLElement | null;
		if (cible?.closest('input, select, textarea, [contenteditable], [role="dialog"]')) return;
		const commande = e.ctrlKey || e.metaKey;
		if (commande && e.key.toLowerCase() === 'z') {
			parcourir(e.shiftKey ? retablir : annuler);
		} else if (active && (e.key === 'Delete' || e.key === 'Backspace')) {
			retirer();
		} else if (active && !commande && e.key.startsWith('Arrow')) {
			const pas = e.shiftKey ? 1 : PAS;
			const dx = e.key === 'ArrowLeft' ? -pas : e.key === 'ArrowRight' ? pas : 0;
			const dy = e.key === 'ArrowUp' ? -pas : e.key === 'ArrowDown' ? pas : 0;
			remplacer(deplacerForme(active, dx, dy));
		} else return;
		e.preventDefault();
	}

	async function geste(action: () => Promise<void>, succes?: string): Promise<boolean> {
		enCours = true;
		const abouti = await tenter(action, succes);
		enCours = false;
		return abouti;
	}

	async function envoyer() {
		const envoyees = formes;
		niveau = await planApi.enregistrerNiveau(
			niveau.id,
			niveauSaisi(envoyees, niveau.revision, orientations),
		);
		//  Le serveur rend les zones dans l'ordre envoyé : chacune y prend son identifiant.
		const ids = new Map(zones.map((f, i) => [f.cle, niveau.zones[i]?.id ?? null]));
		histo = {
			...histo,
			present: envoyees.map((f) => ({ ...f, id: ids.get(f.cle) ?? null })),
		};
		orientations = { ...niveau.orientations };
		reference = signature(histo.present, orientations);
		onEnregistre(niveau);
	}

	const enregistrer = () => geste(envoyer, $t('Niveau enregistré'));

	const reporter = () =>
		geste(async () => {
			await envoyer();
			const rang = zones.findIndex((f) => f.cle === choisie);
			const zone = niveau.zones[rang];
			if (!zone) return;
			niveau = await planApi.reporterCage(zone.id);
			histo = historiqueDe(formesDuNiveau(niveau));
			reference = signature(histo.present, orientations);
			choisie = histo.present.filter((f) => f.nature !== 'contour')[rang]?.cle ?? null;
			onEnregistre(niveau);
		}, $t('La cage est posée sur les autres niveaux dessinés de ce bâtiment.'));

	beforeNavigate(({ cancel, to, willUnload }) => {
		if (!modifie) return;
		//  Fermer ou recharger la page : le navigateur pose lui-même la question.
		cancel();
		if (!willUnload && to?.url) quitterVers(to.url);
	});

	async function quitterVers(url: URL) {
		if (!(await abandonConfirme())) return;
		reference = signature(formes, orientations);
		await tick();
		goto(url);
	}

	//  Échap range l'outil, puis lâche la zone — après la boîte de dialogue ouverte au-dessus.
	let toile: HTMLElement;
	onMount(() => {
		//  Ouvert par « Montrer sur le plan » : les zones montrées viennent à l'écran.
		if (montrees.size) toile.scrollIntoView({ block: 'center' });
		return poserEchap(() => {
			if (decoupage) return void fermerDecoupage();
			if (outil === 'choisir') choisir(null);
			outil = 'choisir';
		});
	});
</script>

<svelte:window on:keydown={auClavier} />

<div class="barre">
	{#if decoupage}
		<strong>{$t('Aperçu du découpage')}</strong>
	{:else}
		<ChoixPastilles
			options={outils}
			bind:valeur={outil}
			tous={false}
			libelle={$t('Outil')}
			defilante={false}
		/>
		<button
			class="btn btn-outline btn-sm"
			bind:this={boutonDecoupage}
			disabled={enCours}
			on:click={ouvrirDecoupage}
		>
			{$t('Découper par les tantièmes')}
		</button>
	{/if}
	{#if outil === 'rectangle'}
		<label class="field nature-neuve">
			{$t('Nature à dessiner')}
			<select bind:value={nature}>
				{#each atelier.natures as n (n.code)}
					<option value={n.code}>{n.libelle}</option>
				{/each}
			</select>
		</label>
	{/if}
	<div class="gestes">
		<button
			class="btn-icon"
			aria-label={$t('Annuler le dernier geste')}
			title={$t('Annuler le dernier geste')}
			disabled={decoupage || !histo.passe.length}
			on:click={() => parcourir(annuler)}
		>
			<IconeAction icone="undo-2" />
		</button>
		<button
			class="btn-icon"
			aria-label={$t('Rétablir')}
			title={$t('Rétablir')}
			disabled={decoupage || !histo.futur.length}
			on:click={() => parcourir(retablir)}
		>
			<IconeAction icone="redo-2" />
		</button>
		<BoutonsZoom {vue} {cadre} onVue={(v) => (vue = v)} />
	</div>
</div>
<p class="aide">
	{decoupage ? $t('Rien ne change tant que vous n’avez pas gardé ce découpage.') : aide}
</p>

<div class="deux-colonnes">
	<div bind:this={toile}>
		<ToileEditeur
			formes={apercu ?? formes}
			fige={decoupage}
			{cadre}
			{vue}
			outil={outil as Outil}
			{nature}
			{choisie}
			{libre}
			{montrees}
			{habiller}
			{orientations}
			entrees={niveau.entrees}
			onVue={(v) => (vue = v)}
			onChoisir={choisir}
			onChanger={changer}
		/>
		<div class="gestes enregistrer">
			<button
				class="btn btn-primary"
				disabled={enCours || decoupage || !modifie}
				aria-busy={enCours}
				on:click={enregistrer}
			>
				{$t('Enregistrer')}
			</button>
			<button class="btn btn-outline" disabled={enCours || decoupage} on:click={onRelire}>
				{$t('Relire le niveau')}
			</button>
			<span class="muted" role="status">
				{modifie ? $t('Changements non enregistrés') : ''}
			</span>
		</div>
	</div>

	<div class="cote-droit">
		{#if decoupage}
			<PanneauDecoupage
				{atelier}
				{formes}
				{poses}
				onApercu={(f) => (apercu = f)}
				onGarder={garderDecoupage}
				onFermer={fermerDecoupage}
			/>
		{:else if active}
			<PanneauZone
				forme={active}
				{atelier}
				{poses}
				{origine}
				{libre}
				{enCours}
				onModifier={remplacer}
				onLibre={(v) => (libre = v)}
				onDupliquer={dupliquer}
				onSupprimer={retirer}
				onReporter={reporter}
			/>
		{:else}
			<fieldset>
				<legend class="libelle-groupe">{$t('Ce qu’on voit de chaque côté')}</legend>
				{#each cotes as c (c.cle)}
					<div class="field">
						<label for="cote-{c.cle}">{c.label}</label>
						<input
							id="cote-{c.cle}"
							type="text"
							maxlength="40"
							placeholder={$t('Rue, jardin, cour…')}
							bind:value={orientations[c.cle]}
						/>
					</div>
				{/each}
			</fieldset>
		{/if}

		<fieldset hidden={decoupage}>
			<legend class="libelle-groupe">{$t('Zones du niveau')}</legend>
			<ul class="liste">
				{#each formes as f (f.cle)}
					{@const habit = habiller(f)}
					<li>
						<button
							class="ligne"
							aria-pressed={f.cle === choisie}
							on:click={() => choisir(f.cle === choisie ? null : f.cle)}
						>
							{#if f.nature === 'lot'}
								{f.lot_ids.length
									? $t('Lot {numero}', { numero: habit.libelle })
									: $t('Lot à attacher')}
							{:else}
								{habit.nom}
							{/if}
						</button>
					</li>
				{/each}
			</ul>
		</fieldset>
	</div>
</div>

<style>
	.barre,
	.gestes {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 0.8rem;
	}
	.barre > .gestes {
		margin-left: auto;
	}
	/*  Les pastilles s'alignent sur les boutons de la barre, sans leur marge de rangée seule. */
	.barre :global(.filters) {
		margin-bottom: 0;
	}
	.nature-neuve {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-size: var(--fs-sm);
	}
	.enregistrer {
		margin-top: 0.6rem;
	}
	.deux-colonnes {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 17rem;
		gap: 1rem;
		align-items: start;
	}
	.cote-droit {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}
	fieldset {
		border: none;
		margin: 0;
		padding: 0;
		min-width: 0;
	}
	.liste {
		max-height: 16rem;
		overflow-y: auto;
		margin: 0;
		padding: 0;
		list-style: none;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
	}
	.ligne {
		width: 100%;
		padding: 0.35rem 0.6rem;
		border: none;
		background: none;
		color: inherit;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}
	.ligne[aria-pressed='true'] {
		background: var(--color-info-fond);
		font-weight: 600;
	}
	@media (hover: hover) and (pointer: fine) {
		.ligne:hover {
			background: var(--color-bg);
		}
	}
</style>

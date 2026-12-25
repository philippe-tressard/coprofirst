<!--
  Le découpage d'un étage par les tantièmes (#3932, spec `plan-des-lots.md` §5) : l'ordre des lots
  de chaque côté du couloir, et ce que chacun reçoit. Le calcul est dans l'API ; ici, on range, on
  regarde l'APERÇU sur le plan, et l'on garde ou non. Tant qu'on n'a pas gardé, le dessin est
  intact ; gardé, il reste à enregistrer, et « Annuler le dernier geste » le reprend.

  Ce qui sera remplacé est dit ici, avant, et sur le bouton lui-même.
-->
<script lang="ts">
	import { onDestroy, onMount, tick } from 'svelte';
	import { plan as planApi, type AtelierNiveau, type DecoupagePropose } from '#lib/api/index.ts';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import {
		ajouter,
		appliquer,
		deplacer,
		rangeesDe,
		retirer,
		traverser,
		zonesRemplacees,
		type Ensemble,
		type Rangees,
	} from '#lib/plan/decoupage.ts';
	import { niveauSaisi, type Forme } from '#lib/plan/formes.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre, fmtPourcent } from '#lib/utils.ts';
	import ChoixLot from './ChoixLot.svelte';

	export let atelier: AtelierNiveau;
	/** Le dessin tel qu'il est, avant la proposition. */
	export let formes: Forme[];
	export let poses: Set<number>;
	/** Le dessin à montrer ; nul, le dessin tel qu'il est. */
	export let onApercu: (formes: Forme[] | null) => void;
	export let onGarder: (formes: Forme[]) => void;
	export let onFermer: () => void;

	let rangees: Rangees = [[], []];
	let proposition: DecoupagePropose | null = null;
	let erreur = '';
	let enCours = false;
	/** Seule la dernière demande compte : on range plus vite que le réseau ne répond. */
	let demande = 0;
	let panneau: HTMLElement;

	$: noms = new Map(atelier.lots.map((l) => [l.id, l.nom_du_lot]));
	$: places = new Set(rangees.flat(2));
	$: libres = atelier.lots.filter((l) => !places.has(l.id));
	$: mesures = new Map(
		proposition?.tient ? proposition.rangees.flat().map((l) => [l.lot_ids[0], l]) : [],
	);
	$: remplacees = proposition ? zonesRemplacees(formes, proposition).length : 0;
	$: cotes = (
		(proposition?.horizontal ?? true)
			? [$t('Rangée du haut, de gauche à droite'), $t('Rangée du bas, de gauche à droite')]
			: [$t('Rangée de gauche, de haut en bas'), $t('Rangée de droite, de haut en bas')]
	).map((titre, i) => ({ titre, cote: i as 0 | 1, lots: rangees[i] }));

	const nomDe = (e: Ensemble) => e.map((id) => noms.get(id) ?? '').join(' + ');

	onMount(() => {
		panneau.focus();
		calculer(null);
	});

	//  Refermé, le panneau n'écoute plus : une réponse tardive reposerait l'aperçu sur l'éditeur.
	onDestroy(() => demande++);

	async function calculer(voulues: Rangees | null) {
		const rang = ++demande;
		enCours = true;
		if (voulues) rangees = voulues;
		const { contours, zones } = niveauSaisi(formes, 0, atelier.niveau.orientations);
		try {
			const recue = await planApi.decouper(atelier.niveau.id, {
				contours,
				zones,
				rangees: voulues,
			});
			if (rang !== demande) return;
			proposition = recue;
			rangees = rangeesDe(recue);
			erreur = '';
			onApercu(recue.zones.length ? appliquer(formes, recue) : null);
		} catch (e) {
			if (rang !== demande) return;
			//  L'ordre demandé reste à l'écran : on le corrige, on ne le refait pas.
			proposition = null;
			erreur = messageErreur(e);
			onApercu(null);
		}
		enCours = false;
	}

	/** Le bouton qu'on vient d'actionner suit son lot : le geste se répète au clavier. */
	async function ranger(suivantes: Rangees, bouton?: string) {
		calculer(suivantes);
		if (!bouton) return;
		await tick();
		const cible = panneau.querySelector<HTMLButtonElement>(`[data-geste="${bouton}"]`);
		if (cible && !cible.disabled) cible.focus();
		else cible?.closest('li')?.querySelector<HTMLButtonElement>('button:enabled')?.focus();
	}

	function garder() {
		if (proposition) onGarder(appliquer(formes, proposition));
	}
</script>

<section
	class="panneau"
	bind:this={panneau}
	tabindex="-1"
	aria-label={$t('Découper par les tantièmes')}
	aria-busy={enCours}
>
	<p class="libelle-groupe">{$t('Découper par les tantièmes')}</p>
	<p class="aide">
		{$t(
			'Rangez les lots comme on les rencontre le long du couloir : leurs surfaces suivent leurs tantièmes, un balcon comptant pour moitié. C’est un premier jet, à corriger sur le plan.',
		)}
	</p>
	{#if proposition && !proposition.couloir}
		<p class="aide">
			{$t(
				'Aucun couloir n’est dessiné. Dessinez-le d’abord, avec les cages : le découpage les contourne.',
			)}
		</p>
	{/if}
	{#if proposition && !proposition.tantiemes && places.size}
		<p class="avis">
			{$t(
				'Aucune clé de charges ne couvre ces lots : l’étage est partagé en surfaces égales, sans tantièmes.',
			)}
		</p>
	{/if}

	{#each cotes as c (c.cote)}
		<div role="group" aria-label={c.titre}>
			<p class="titre-rangee">{c.titre}</p>
			{#if c.lots.length}
				<ol>
					{#each c.lots as ensemble, i (ensemble[0])}
						{@const cle = ensemble[0]}
						{@const nom = nomDe(ensemble)}
						{@const mesure = mesures.get(cle)}
						<li>
							<span class="nom">{nom}</span>
							<span class="mesure" class:perimee={enCours}>
								{#if mesure}
									{$t('{superficie} m²', {
										superficie: fmtNombre(mesure.surface),
									})}{#if mesure.ecart !== null}{SEPARATEUR.point}<span
											class:a-verifier={mesure.a_verifier}
											title={$t('Écart entre la surface et les tantièmes')}
										>
											{mesure.ecart > 0 ? '+' : ''}{fmtPourcent(mesure.ecart)}
										</span>{/if}
								{/if}
							</span>
							<span class="gestes">
								<button
									class="btn-icon-edit"
									data-geste="avant-{cle}"
									disabled={i === 0}
									title={$t('Monter')}
									aria-label={$t('Monter {nom}', { nom })}
									on:click={() => ranger(deplacer(rangees, c.cote, i, -1), `avant-${cle}`)}
								>
									<IconeAction icone="arrow-up" />
								</button>
								<button
									class="btn-icon-edit"
									data-geste="apres-{cle}"
									disabled={i === c.lots.length - 1}
									title={$t('Descendre')}
									aria-label={$t('Descendre {nom}', { nom })}
									on:click={() => ranger(deplacer(rangees, c.cote, i, 1), `apres-${cle}`)}
								>
									<IconeAction icone="arrow-down" />
								</button>
								<button
									class="btn-icon-edit"
									data-geste="cote-{cle}"
									title={$t('Changer de rangée')}
									aria-label={$t('Changer {nom} de rangée', { nom })}
									on:click={() => ranger(traverser(rangees, c.cote, i), `cote-${cle}`)}
								>
									<IconeAction icone="arrow-up-down" />
								</button>
								<button
									class="btn-icon-edit"
									title={$t('Ne pas placer')}
									aria-label={$t('Ne pas placer {nom}', { nom })}
									on:click={() => ranger(retirer(rangees, c.cote, i))}
								>
									<IconeAction icone="x" />
								</button>
							</span>
							{#if mesure?.reserve}
								<span class="reserve">
									{mesure.reserve === 'sans_tantiemes'
										? $t('Sans tantièmes : surface moyenne')
										: $t('Aussi sur un autre étage : une part de ses tantièmes')}
								</span>
							{/if}
						</li>
					{/each}
				</ol>
			{:else}
				<p class="muted vide">{$t('Aucun lot de ce côté.')}</p>
			{/if}
		</div>
	{/each}

	{#if libres.length}
		<div class="field">
			<label for="decoupage-lot">{$t('Ajouter un lot au découpage')}</label>
			<ChoixLot
				id="decoupage-lot"
				lots={libres}
				{poses}
				onChoisir={(lot) => ranger(ajouter(rangees, lot))}
			/>
		</div>
	{/if}

	<div role="status">
		{#if erreur}
			<p class="avis">{erreur}</p>
		{:else if proposition && !proposition.tient}
			<p class="avis">
				{$t('La place manque pour ces lots : changez-en un de côté, ou retirez-le.')}
			</p>
		{:else if proposition && places.size}
			{#if remplacees}
				<p class="avis">
					{$tn(
						'{n} zone de lot déjà dessinée sera remplacée, avec ses portes.',
						'{n} zones de lot déjà dessinées seront remplacées, avec leurs portes.',
						remplacees,
						{ n: fmtNombre(remplacees) },
					)}
				</p>
			{/if}
			{#if proposition.surface_libre >= 1}
				<p class="aide">
					{$t('{n} m² restent sans zone.', { n: fmtNombre(proposition.surface_libre) })}
				</p>
			{/if}
		{/if}
	</div>

	<div class="decision">
		<button
			class="btn btn-primary btn-sm"
			disabled={enCours || !proposition?.zones.length}
			on:click={garder}
		>
			{remplacees ? $t('Remplacer par ce découpage') : $t('Garder ce découpage')}
		</button>
		<button class="btn btn-outline btn-sm" on:click={onFermer}>{$t('Annuler')}</button>
	</div>
</section>

<style>
	.panneau {
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
		outline: none;
	}
	p {
		margin: 0;
	}
	.titre-rangee {
		margin-bottom: 0.3rem;
		font-size: var(--fs-sm);
		font-weight: 600;
	}
	ol {
		margin: 0;
		padding: 0;
		list-style: none;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
	}
	li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: center;
		gap: 0.1rem 0.4rem;
		padding: 0.35rem 0.6rem;
	}
	li + li {
		border-top: 1px solid var(--color-border);
	}
	.nom,
	.reserve {
		grid-column: 1 / -1;
		overflow-wrap: anywhere;
	}
	.reserve,
	.mesure,
	.vide {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.mesure {
		font-variant-numeric: tabular-nums;
	}
	/*  La mesure affichée est celle d'avant le geste : elle attend la suivante, en
	    italique et non voilée (#4042), « Garder » restant désactivé d'ici là. */
	.perimee {
		font-style: italic;
	}
	.a-verifier,
	.avis {
		color: var(--color-warning-texte);
	}
	.avis {
		font-size: var(--fs-sm);
	}
	.gestes,
	.decision {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem;
	}
	.decision {
		gap: 0.4rem;
	}
</style>

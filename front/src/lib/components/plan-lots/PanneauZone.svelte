<!--
  Le panneau de l'éditeur du plan (#3931) pour la forme CHOISIE : sa nature, ses lots, sa
  position et ses mesures en mètres, ses gestes. C'est aussi le chemin au clavier de tout ce que
  la toile fait à la souris (`standards/11` §2).

  Un lot s'attache à une zone de lot, de balcon ou de terrasse ; une zone peut en porter
  plusieurs (deux logements réunis). Les lots de l'étage viennent d'abord, ceux déjà dessinés
  sont dits tels : un duplex se dessine deux fois.
-->
<script lang="ts">
	import type { AtelierNiveau, NatureZone } from '#lib/api/index.ts';
	import PastilleRetirable from '#lib/components/PastilleRetirable.svelte';
	import { t } from '#lib/i18n/index.ts';
	import {
		aireDe,
		boiteDe,
		deplacerForme,
		estRectangle,
		etirer,
		type Boite,
		type Forme,
	} from '#lib/plan/formes.ts';
	import { fmtNombre, nombreOuNull } from '#lib/utils.ts';

	export let forme: Forme;
	export let atelier: AtelierNiveau;
	/** Les lots posés sur ce niveau, dans le dessin en cours. */
	export let poses: Set<number>;
	/** Le coin haut gauche du contour : les positions se lisent à partir de lui. */
	export let origine: [number, number];
	export let libre: boolean;
	export let enCours: boolean;
	export let onModifier: (forme: Forme) => void;
	export let onLibre: (libre: boolean) => void;
	export let onDupliquer: () => void;
	export let onSupprimer: () => void;
	export let onReporter: () => void;

	const PORTENT_UN_LOT: Forme['nature'][] = ['lot', 'balcon', 'terrasse'];

	$: zone = forme.nature !== 'contour';
	$: boite = boiteDe(forme.points);
	$: rectangulaire = estRectangle(forme.points);
	$: attaches = forme.lot_ids.flatMap((id) => atelier.lots.find((l) => l.id === id) ?? []);
	$: libres = atelier.lots.filter((l) => !forme.lot_ids.includes(l.id));
	$: listes = [
		{ titre: $t('À cet étage'), lots: libres.filter((l) => l.au_niveau) },
		{ titre: $t('Ailleurs'), lots: libres.filter((l) => !l.au_niveau) },
	].filter((g) => g.lots.length);
	$: mesures = [
		{ id: 'gauche', label: $t('Gauche (m)'), valeur: boite[0] - origine[0] },
		{ id: 'haut', label: $t('Haut (m)'), valeur: boite[1] - origine[1] },
		{ id: 'largeur', label: $t('Largeur (m)'), valeur: boite[2] - boite[0] },
		{ id: 'hauteur', label: $t('Hauteur (m)'), valeur: boite[3] - boite[1] },
	] as const;

	const auCentimetre = (v: number) => Math.round(v * 100) / 100;

	function changerNature(nature: NatureZone) {
		onModifier({
			...forme,
			nature,
			lot_ids: PORTENT_UN_LOT.includes(nature) ? forme.lot_ids : [],
			colonne: nature === 'cage' ? forme.colonne : null,
			circulation_perimetre_id: nature === 'cage' ? forme.circulation_perimetre_id : null,
		});
	}

	function attacher(champ: HTMLSelectElement) {
		const id = nombreOuNull(champ.value);
		champ.value = '';
		if (id !== null) onModifier({ ...forme, lot_ids: [...forme.lot_ids, id] });
	}

	function mesurer(id: (typeof mesures)[number]['id'], champ: HTMLInputElement) {
		const v = nombreOuNull(champ.value);
		if (v === null) return;
		if (id === 'gauche') return onModifier(deplacerForme(forme, origine[0] + v - boite[0], 0));
		if (id === 'haut') return onModifier(deplacerForme(forme, 0, origine[1] + v - boite[1]));
		const cible: Boite = [...boite];
		if (id === 'largeur') cible[2] = boite[0] + v;
		else cible[3] = boite[1] + v;
		if (v > 0) onModifier(etirer(forme, cible));
	}
</script>

<div class="panneau">
	{#if zone}
		<div class="field">
			<label for="zone-nature">{$t('Nature de la zone')}</label>
			<select
				id="zone-nature"
				value={forme.nature}
				on:change={(e) => changerNature(e.currentTarget.value as NatureZone)}
			>
				{#each atelier.natures as n (n.code)}
					<option value={n.code}>{n.libelle}</option>
				{/each}
			</select>
		</div>
	{:else}
		<p class="muted">{$t('Le contour du niveau : ce que les murs extérieurs enferment.')}</p>
	{/if}

	{#if PORTENT_UN_LOT.includes(forme.nature)}
		<div class="field">
			<label for="zone-lot">{$t('Attacher un lot')}</label>
			{#if attaches.length}
				<div class="attaches">
					{#each attaches as l (l.id)}
						<PastilleRetirable
							prefixe={l.numero}
							nom={l.nom_du_lot}
							aideRetirer={$t('Détacher ce lot')}
							on:click={() =>
								onModifier({ ...forme, lot_ids: forme.lot_ids.filter((id) => id !== l.id) })}
						/>
					{/each}
				</div>
			{/if}
			<select id="zone-lot" value="" on:change={(e) => attacher(e.currentTarget)}>
				<option value="">{$t('Choisir un lot…')}</option>
				{#each listes as g (g.titre)}
					<optgroup label={g.titre}>
						{#each g.lots as l (l.id)}
							<option value={l.id}>
								{poses.has(l.id) || l.place
									? $t('{lot}, n° {numero} (déjà dessiné)', {
											lot: l.nom_du_lot,
											numero: l.numero,
										})
									: $t('{lot}, n° {numero}', { lot: l.nom_du_lot, numero: l.numero })}
							</option>
						{/each}
					</optgroup>
				{/each}
			</select>
		</div>
	{/if}

	{#if forme.nature === 'cage'}
		<div class="field">
			<label for="zone-circulation">{$t('Escalier ou ascenseur')}</label>
			<select
				id="zone-circulation"
				value={forme.circulation_perimetre_id ?? ''}
				on:change={(e) =>
					onModifier({ ...forme, circulation_perimetre_id: nombreOuNull(e.currentTarget.value) })}
			>
				<option value="">{$t('Non précisée')}</option>
				{#each atelier.circulations as c (c.id)}
					<option value={c.id}>{c.libelle}</option>
				{/each}
			</select>
		</div>
		<button class="btn btn-outline btn-sm" disabled={enCours} on:click={onReporter}>
			{$t('Enregistrer et reporter sur les autres niveaux')}
		</button>
	{/if}

	<div class="mesures">
		{#each mesures as m (m.id)}
			<div class="field">
				<label for="zone-{m.id}">{m.label}</label>
				<input
					id="zone-{m.id}"
					type="number"
					step="0.1"
					value={auCentimetre(m.valeur)}
					on:change={(e) => mesurer(m.id, e.currentTarget)}
				/>
			</div>
		{/each}
	</div>
	<p class="muted surface">
		{$t('Surface dessinée : {n} m²', { n: fmtNombre(Math.round(aireDe(forme.points) * 10) / 10) })}
	</p>

	{#if rectangulaire}
		<label class="case">
			<input type="checkbox" checked={libre} on:change={(e) => onLibre(e.currentTarget.checked)} />
			{$t('Régler sommet par sommet')}
		</label>
	{/if}

	<div class="gestes">
		<button class="btn btn-outline btn-sm" on:click={onDupliquer}>{$t('Dupliquer')}</button>
		<button class="btn btn-outline btn-sm" on:click={onSupprimer}>{$t('Retirer du plan')}</button>
	</div>
</div>

<style>
	.panneau {
		display: flex;
		flex-direction: column;
		align-items: stretch;
		gap: 0.6rem;
	}
	.panneau > .btn {
		align-self: flex-start;
	}
	.attaches,
	.gestes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}
	.attaches {
		margin-bottom: 0.4rem;
	}
	.mesures {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0 0.6rem;
	}
	.surface {
		margin: 0;
		font-size: var(--fs-sm);
	}
</style>

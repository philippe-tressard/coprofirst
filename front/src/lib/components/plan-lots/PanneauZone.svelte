<!--
  Le panneau de l'éditeur du plan (#3931) pour la forme CHOISIE : sa nature, ses lots, sa
  position et ses mesures en mètres, ses gestes. C'est aussi le chemin au clavier de tout ce que
  la toile fait à la souris (`standards/11` §2).

  Un signe (#3999) n'a qu'une place et, pour la sortie, une direction.

  Un lot s'attache à une zone de lot, de balcon ou de terrasse ; une zone peut en porter
  plusieurs (deux logements réunis). Les lots de l'étage viennent d'abord, ceux déjà dessinés
  sont dits tels : un duplex se dessine deux fois.
-->
<script lang="ts">
	import type { AngleSigne, AtelierNiveau, NatureSigne, NatureZone } from '#lib/api/index.ts';
	import PastilleRetirable from '#lib/components/PastilleRetirable.svelte';
	import { t } from '#lib/i18n/index.ts';
	import {
		aireDe,
		boiteDe,
		deplacerForme,
		estRectangle,
		estZone,
		etirer,
		type Boite,
		type Forme,
	} from '#lib/plan/formes.ts';
	import { fmtNombre, nombreOuNull } from '#lib/utils.ts';
	import ChoixLot from './ChoixLot.svelte';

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
	const SE_SUPERPOSENT: Forme['nature'][] = ['escalier', 'ascenseur', 'cage'];

	$: ponctuel = forme.nature === 'signe';
	$: signe = atelier.signes.find((s) => s.nature === forme.signe);
	$: directions = [
		{ angle: 0, libelle: $t('En haut') },
		{ angle: 90, libelle: $t('À droite') },
		{ angle: 180, libelle: $t('En bas') },
		{ angle: 270, libelle: $t('À gauche') },
	] as const;
	$: boite = boiteDe(forme.points);
	$: rectangulaire = estRectangle(forme.points);
	$: attaches = forme.lot_ids.flatMap((id) => atelier.lots.find((l) => l.id === id) ?? []);
	$: libres = atelier.lots.filter((l) => !forme.lot_ids.includes(l.id));
	$: mesures = [
		{ id: 'gauche', label: $t('Gauche (m)'), valeur: boite[0] - origine[0] },
		{ id: 'haut', label: $t('Haut (m)'), valeur: boite[1] - origine[1] },
		...(ponctuel
			? []
			: ([
					{ id: 'largeur', label: $t('Largeur (m)'), valeur: boite[2] - boite[0] },
					{ id: 'hauteur', label: $t('Hauteur (m)'), valeur: boite[3] - boite[1] },
				] as const)),
	] as const;

	const auCentimetre = (v: number) => Math.round(v * 100) / 100;

	function changerNature(nature: NatureZone) {
		onModifier({
			...forme,
			nature,
			nom: nature === 'local_technique' ? forme.nom : '',
			lot_ids: PORTENT_UN_LOT.includes(nature) ? forme.lot_ids : [],
			colonne: SE_SUPERPOSENT.includes(nature) ? forme.colonne : null,
			circulation_perimetre_id: SE_SUPERPOSENT.includes(nature)
				? forme.circulation_perimetre_id
				: null,
		});
	}

	function changerSigne(nature: NatureSigne) {
		const oriente = atelier.signes.find((s) => s.nature === nature)?.oriente;
		onModifier({ ...forme, signe: nature, angle: oriente ? forme.angle : 0 });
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
	{#if ponctuel}
		<div class="field">
			<label for="signe-nature">{$t('Repère')}</label>
			<select
				id="signe-nature"
				value={forme.signe}
				on:change={(e) => changerSigne(e.currentTarget.value as NatureSigne)}
			>
				{#each atelier.signes as s (s.nature)}
					<option value={s.nature}>{s.libelle}</option>
				{/each}
			</select>
		</div>
		{#if signe?.oriente}
			<div class="field">
				<label for="signe-direction">{$t('Vers où')}</label>
				<select
					id="signe-direction"
					value={forme.angle}
					on:change={(e) =>
						onModifier({ ...forme, angle: Number(e.currentTarget.value) as AngleSigne })}
				>
					{#each directions as d (d.angle)}
						<option value={d.angle}>{d.libelle}</option>
					{/each}
				</select>
			</div>
		{/if}
	{:else if estZone(forme)}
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

	{#if forme.nature === 'local_technique'}
		<div class="field">
			<label for="zone-nom">{$t('Nom du local')}</label>
			<input
				id="zone-nom"
				type="text"
				maxlength="40"
				placeholder={$t('Poubelles, local vélos…')}
				aria-describedby="zone-nom-aide"
				value={forme.nom}
				on:input={(e) => onModifier({ ...forme, nom: e.currentTarget.value })}
			/>
			<p class="muted aide-nom" id="zone-nom-aide">
				{$t('Ce qu’il est, jamais le nom d’une personne. Les résidents ne le voient pas.')}
			</p>
		</div>
	{/if}

	{#if PORTENT_UN_LOT.includes(forme.nature)}
		<div class="field">
			<label for="zone-lot">{$t('Attacher un lot')}</label>
			{#if attaches.length}
				<div class="attaches">
					{#each attaches as l (l.id)}
						<PastilleRetirable
							nom={l.nom_du_lot}
							aideRetirer={$t('Détacher ce lot')}
							on:click={() =>
								onModifier({ ...forme, lot_ids: forme.lot_ids.filter((id) => id !== l.id) })}
						/>
					{/each}
				</div>
			{/if}
			<ChoixLot
				id="zone-lot"
				lots={libres}
				{poses}
				onChoisir={(id) => onModifier({ ...forme, lot_ids: [...forme.lot_ids, id] })}
			/>
		</div>
	{/if}

	{#if SE_SUPERPOSENT.includes(forme.nature)}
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
	{#if !ponctuel}
		<p class="muted surface">
			{$t('Surface dessinée : {n} m²', {
				n: fmtNombre(Math.round(aireDe(forme.points) * 10) / 10),
			})}
		</p>
	{/if}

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
	.surface,
	.aide-nom {
		margin: 0;
		font-size: var(--fs-sm);
	}
</style>

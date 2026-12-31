<!--
  Désactiver le badge perdu ou volé (#4370) : ici, et là où il ouvre. Les deux cases
  sont exigées : marqué « Perdu » ici, il ouvrirait encore. Deux badges demandés : deux
  anciens au plus, cochés dans la liste.
-->
<script lang="ts">
	import type { DemandeDetail } from '#lib/api/index.ts';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import LibelleGroupe from '#lib/components/LibelleGroupe.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { siteNomStore } from '#lib/stores/pageConfig.ts';
	import { basculerDans } from '#lib/utils.ts';
	import LienSite from './LienSite.svelte';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let onValider: (objetIds: number[]) => void;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;

	/** `0` : il n'est pas dans la liste ; `null` : pas encore choisi. */
	let choix: number | null =
		demande.remplacables.length === 0
			? 0
			: demande.remplacables.length === 1
				? demande.remplacables[0].id
				: null;
	let coches = new Set<number>();
	let absents = false;
	let marque = false;
	let coupe = false;

	$: plusieurs = demande.quantite > 1 && demande.remplacables.length > 1;
	$: anciens = plusieurs ? [...coches] : choix ? [choix] : [];
	$: aChoisir = plusieurs ? !coches.size && !absents : choix === null;
	$: incomplet = aChoisir || !coupe || (anciens.length > 0 && !marque);

	function cocher(id: number) {
		coches = basculerDans(coches, id);
		if (coches.size) absents = false;
	}
</script>

<GesteEnPlace
	libelle={plusieurs ? $t('Les anciens sont désactivés') : $t('L’ancien est désactivé')}
	{enCours}
	desactive={incomplet}
	{onAnnuler}
	{libelleAnnuler}
	onValider={() => onValider(anciens)}
>
	{#if plusieurs}
		<LibelleGroupe
			titre={demande.raison === 'vol' ? $t('Badges volés') : $t('Badges perdus')}
			requis
			vide={aChoisir}
			id="anciens-{demande.id}"
		>
			<div class="choix">
				{#each demande.remplacables as b (b.id)}
					<label class="case">
						<input
							type="checkbox"
							checked={coches.has(b.id)}
							disabled={!coches.has(b.id) && coches.size >= demande.quantite}
							on:change={() => cocher(b.id)}
						/>
						{b.code}{b.lot ? SEPARATEUR.tiret + b.lot : ''} ({b.statut_libelle})
					</label>
				{/each}
				<label class="case">
					<input type="checkbox" bind:checked={absents} disabled={coches.size > 0} />
					{$t('Ils ne sont pas dans la liste')}
				</label>
			</div>
			<span class="aide">{$t('Ils ouvrent encore tant qu’ils ne sont pas désactivés.')}</span>
		</LibelleGroupe>
	{:else if demande.remplacables.length}
		<label class="field">
			<span>
				{demande.raison === 'vol' ? $t('Badge volé') : $t('Badge perdu')}<EtoileRequis
					vide={choix === null}
				/>
			</span>
			<select bind:value={choix}>
				{#if demande.remplacables.length > 1}
					<option value={null}>{$t('— choisir un badge —')}</option>
				{/if}
				{#each demande.remplacables as b (b.id)}
					<option value={b.id}>{b.code}{b.lot ? ` — ${b.lot}` : ''} ({b.statut_libelle})</option>
				{/each}
				<option value={0}>{$t('Il n’est pas dans la liste')}</option>
			</select>
			<span class="aide">{$t('Il ouvre encore tant qu’il n’est pas désactivé.')}</span>
		</label>
	{:else}
		<p class="aide">
			{$t(
				'Aucun badge de ce type n’est enregistré pour ce lot : il ouvre encore tant qu’il n’est pas désactivé.',
			)}
		</p>
	{/if}
	{#if anciens.length}
		<label class="case">
			<input type="checkbox" bind:checked={marque} />
			{anciens.length > 1
				? $t('Les marquer « Perdu » dans {site}', { site: $siteNomStore })
				: $t('Le marquer « Perdu » dans {site}', { site: $siteNomStore })}
		</label>
	{/if}
	<LienSite {demande} />
	<label class="case">
		<input type="checkbox" bind:checked={coupe} />
		{#if demande.site}
			{$t('Désactivé dans {site}', { site: demande.site })}
		{:else if demande.type === 'vigik'}
			{$t('Désactivé sur le lecteur')}
		{:else}
			{$t('Désactivée sur le site des télécommandes')}
		{/if}
	</label>
</GesteEnPlace>

<style>
	.choix {
		display: grid;
		gap: 0.6rem;
	}
</style>

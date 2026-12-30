<!--
  Désactiver le badge perdu ou volé (#4370) : dans Hostachy, et là où il ouvre. Les deux cases
  sont exigées : marqué « Perdu » ici, il ouvrirait encore.
-->
<script lang="ts">
	import type { DemandeDetail } from '#lib/api/index.ts';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let onValider: (objetId: number | null) => void;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;

	/** `0` : il n'est pas dans la liste ; `null` : pas encore choisi. */
	let choix: number | null =
		demande.remplacables.length === 0
			? 0
			: demande.remplacables.length === 1
				? demande.remplacables[0].id
				: null;
	let marque = false;
	let coupe = false;

	$: inscrit = !!choix;
	$: incomplet = choix === null || !coupe || (inscrit && !marque);
</script>

<GesteEnPlace
	libelle={$t('L’ancien est désactivé')}
	{enCours}
	desactive={incomplet}
	{onAnnuler}
	{libelleAnnuler}
	onValider={() => onValider(choix || null)}
>
	{#if demande.remplacables.length}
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
			{$t('Aucun badge de ce type n’est enregistré pour ce lot.')}{SEPARATEUR.tiret}{$t(
				'il ouvre encore tant qu’il n’est pas désactivé.',
			)}
		</p>
	{/if}
	{#if inscrit}
		<label class="field case">
			<input type="checkbox" bind:checked={marque} />
			{$t('Le marquer « Perdu » dans Hostachy')}
		</label>
	{/if}
	<label class="field case">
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

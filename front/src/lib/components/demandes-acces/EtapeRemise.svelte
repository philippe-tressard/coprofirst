<!--
  Remettre au demandeur (#4370) : par qui, quand, où. Sa boîte aux lettres d'abord ; celle du
  bailleur ne se propose que pour un locataire. Le demandeur en est prévenu, s'il a un compte.
-->
<script lang="ts">
	import type { DemandeDetail, RemiseBadge } from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { jourIso } from '#lib/date.ts';
	import { ceQuIlApprend, lieuxDeRemise } from '#lib/demandes-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { currentUser } from '#lib/stores/auth.ts';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let onValider: (remise: RemiseBadge) => void;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;

	/** `0` : une autre personne, dont on écrit le nom. */
	const parDefaut = () => {
		if (demande.remis_par_id) return demande.remis_par_id;
		if (demande.remis_par_nom && demande.remis_le) return 0;
		return demande.remettants.find((r) => r.id === $currentUser?.id)?.id ?? null;
	};

	let par: number | null = parDefaut();
	let autre = demande.remis_par_id ? '' : (demande.remis_par_nom ?? '');
	let le = demande.remis_le ?? jourIso();
	let lieu: string = demande.remis_lieu ?? 'bal_demandeur';

	$: incomplet = par === null || (par === 0 && !autre.trim()) || !le || !lieu;

	const valider = () =>
		onValider({
			remis_par_id: par || null,
			remis_par_nom: par === 0 ? autre.trim() : null,
			le,
			lieu: lieu as RemiseBadge['lieu'],
		});
</script>

<GesteEnPlace
	libelle={$t('Valider la remise')}
	{enCours}
	desactive={incomplet}
	{onAnnuler}
	{libelleAnnuler}
	onValider={valider}
>
	<div class="form-grid">
		<label class="field">
			<span>{$t('Remis par')}<EtoileRequis vide={par === null} /></span>
			<select bind:value={par}>
				<option value={null}>{$t('— choisir une personne —')}</option>
				{#each demande.remettants as r (r.id)}
					<option value={r.id}>{r.nom}</option>
				{/each}
				<option value={0}>{$t('Une autre personne')}</option>
			</select>
		</label>
		<label class="field">
			<span>{$t('Le')}<EtoileRequis vide={!le} /></span>
			<input type="date" bind:value={le} max={jourIso()} />
		</label>
		{#if par === 0}
			<label class="field">
				<span>{$t('Son nom')}<EtoileRequis vide={!autre.trim()} /></span>
				<input type="text" bind:value={autre} maxlength="120" autocomplete="off" />
			</label>
		{/if}
	</div>
	<div class="lieu">
		<ChoixPastilles
			options={lieuxDeRemise(demande, $t)}
			bind:valeur={lieu}
			tous={false}
			defilante={false}
			radio="remise-lieu-{demande.id}"
			libelle={$t('Où')}
			libelleVisible
			requis
		/>
	</div>
	<p class="aide">
		{ceQuIlApprend(demande, $t('Le demandeur est prévenu dans l’application.'), $t)}
	</p>
</GesteEnPlace>

<style>
	.lieu {
		margin: 0.8rem 0;
	}
</style>

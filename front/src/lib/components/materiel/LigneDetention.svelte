<!--
  Un exemplaire EN MAIN (#4362) : qui l'a, depuis quand, jusqu'à quand, comment le joindre, et
  ses gestes. Un objet à trois exemplaires en a jusqu'à trois.
-->
<script lang="ts">
	import type { Detention, ObjetCommun } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import LiensContact from '#lib/components/LiensContact.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import type { GestesObjet } from '#lib/materiel-gestes.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let objet: ObjetCommun;
	export let detention: Detention;
	export let gestes: GestesObjet;
	/** Le geste attendu sur cette fiche est ici : une seule action primaire par carte. */
	export let principal = false;
	export let onConfier: () => void;
	export let onDate: () => void;

	const { enCours } = gestes;

	$: d = detention;
	$: fige = $enCours !== null;
</script>

<div class="ligne-detention">
	<div class="qui">
		<strong>👤 {d.moi ? $t('Vous') : d.nom}</strong>
		{#if d.fonction}{SEPARATEUR.tiret}{d.fonction}{/if}
		{#if d.en_retard}<Badge teinte="badge-red">{$t('En retard')}</Badge>{/if}
		<LiensContact telephone={d.telephone} courriel={d.courriel} />
	</div>
	<div class="text-muted-sm">
		{$t('depuis le {date}', { date: fmtDate(d.pris_le) })}{SEPARATEUR.point}{d.retour_prevu
			? $t('retour attendu le {date}', { date: fmtDate(d.retour_prevu) })
			: $t(
					'garde permanente',
				)}{#if d.saisi_par_nom && d.saisi_par_nom !== d.nom}{SEPARATEUR.point}{$t(
				'noté par {auteur}',
				{ auteur: d.saisi_par_nom },
			)}{/if}
	</div>
	<div class="gestes">
		<button
			type="button"
			class="btn btn-sm"
			class:btn-primary={principal}
			class:btn-outline={!principal}
			disabled={fige}
			on:click={() => gestes.rendre(objet, d)}
		>
			{d.moi ? $t('Je rends') : $t('Rendu')}
		</button>
		{#if !d.moi}
			<button
				type="button"
				class="btn btn-sm btn-outline"
				disabled={fige}
				on:click={() => gestes.prendre(objet, d)}
			>
				{$t('Je le prends')}
			</button>
		{/if}
		<button type="button" class="btn btn-sm btn-outline" disabled={fige} on:click={onConfier}>
			{$t('Confier à…')}
		</button>
		<button type="button" class="btn btn-sm btn-outline" disabled={fige} on:click={onDate}>
			{$t('Autre date')}
		</button>
		<button
			type="button"
			class="btn btn-sm btn-outline"
			disabled={fige}
			on:click={() => gestes.perdre(objet, d)}
		>
			{$t('Perdu')}
		</button>
	</div>
</div>

<style>
	.ligne-detention {
		padding: 0.6rem 0;
		border-bottom: 1px solid var(--color-border);
		overflow-wrap: anywhere;
	}
	.qui {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.15rem 0.6rem;
	}
	.gestes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 0.5rem;
	}
</style>

<!--
  Les BAUX d'une fiche du conseil (#3780) — ceux de la personne (bailleur ou locataire) ou
  ceux du lot, en cours et passés. Le locataire sans compte est celui que le bail décrit :
  ses coordonnées viennent du bail, et c'est le seul endroit où le conseil les lit.
-->
<script lang="ts">
	import type { BailFiche } from '#lib/api/index.ts';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { versFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import PersonneFiche from './PersonneFiche.svelte';

	export let baux: BailFiche[];
	/** Sur la fiche d'un lot : la colonne « Lot » ne dirait que lui. */
	export let sansLot = false;
</script>

{#if baux.length === 0}
	<p class="muted">{$t('Aucun bail enregistré.')}</p>
{:else}
	<div class="table-wrap">
		<table class="table">
			<thead>
				<tr>
					{#if !sansLot}<th>{$t('Lot')}</th>{/if}
					<th>{$t('Locataire')}</th>
					<th>{$t('Bailleur')}</th>
					<th>{$t('Période')}</th>
					<th>{$t('État')}</th>
					<th>{$t('Objets remis, notes')}</th>
				</tr>
			</thead>
			<tbody>
				{#each baux as b (b.id)}
					<tr>
						{#if !sansLot}
							<td><a href={versFiche($lieu.url, 'lot', b.lot_id)}>{b.lot_nom}</a></td>
						{/if}
						<td><PersonneFiche personne={b.locataire} coordonnees /></td>
						<td><PersonneFiche personne={b.bailleur} /></td>
						<td>
							{fmtDate(b.date_entree)}{SEPARATEUR.fleche}{fmtDate(
								b.date_sortie_reelle ?? b.date_sortie_prevue,
							)}
						</td>
						<td><BadgeStatutBail statut={b.statut} compact /></td>
						<td>
							{#each b.objets as o (o.id)}
								<div>{fmtNombre(o.quantite)} × {o.libelle}</div>
							{/each}
							{#if b.notes}<div class="notes">{b.notes}</div>{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}

<style>
	.notes {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		white-space: pre-line;
	}
</style>

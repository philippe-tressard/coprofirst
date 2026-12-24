<!--
  Les BAUX d'une fiche du conseil (#3780) — ceux de la personne (bailleur ou locataire) ou
  ceux du lot, en cours et passés. Le locataire sans compte est celui que le bail décrit :
  ses coordonnées viennent du bail, et c'est le seul endroit où le conseil les lit. Sur sa
  propre fiche (`soi`, #4026), le serveur ne sert que des noms, et les notes au bailleur seul.
-->
<script lang="ts">
	import type { BailDeMaFiche } from '#lib/api/index.ts';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import { entreeDuBail } from '#lib/bail.ts';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import LienLot from './LienLot.svelte';
	import PersonneFiche from './PersonneFiche.svelte';

	export let baux: BailDeMaFiche[];
	export let soi = false;
	/** Sur la fiche d'un lot : la colonne « Lot » ne dirait que lui. */
	export let sansLot = false;
	import TableFiche from './TableFiche.svelte';
</script>

<TableFiche vide={baux.length === 0} messageVide={$t('Aucun bail enregistré.')}>
	<svelte:fragment slot="entetes">
		{#if !sansLot}<th>{$t('Lot')}</th>{/if}
		<th>{$t('Locataire')}</th>
		<th>{$t('Bailleur')}</th>
		<th>{$t('Période')}</th>
		<th>{$t('État')}</th>
		<th>{$t('Objets remis, notes')}</th>
	</svelte:fragment>
	{#each baux as b (b.id)}
		<tr>
			{#if !sansLot}
				<td><LienLot id={b.lot_id} nom={b.lot_nom} {soi} /></td>
			{/if}
			<td><PersonneFiche personne={b.locataire} coordonnees /></td>
			<td><PersonneFiche personne={b.bailleur} /></td>
			<td>
				{entreeDuBail(b, $t, fmtDate)}{SEPARATEUR.fleche}{fmtDate(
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
</TableFiche>

<style>
	.notes {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		white-space: pre-line;
	}
</style>

<!--
  Les DOSSIERS d'une fiche du conseil (#3780) : ceux que la personne a ouverts, ou ceux
  qui portent sur le lot. Le serveur ne rend que ceux que le lecteur peut lire
  (`ticket_visible`) ; le numéro et le titre mènent au dossier.
-->
<script lang="ts">
	import type { AffaireDeMaFiche } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lienTicket } from '#lib/tickets.ts';

	export let affaires: AffaireDeMaFiche[];
	/** Sur la fiche d'un lot : la colonne « Lot » ne dirait que lui. */
	export let sansLot = false;
	import PersonneFiche from './PersonneFiche.svelte';
	import TableFiche from './TableFiche.svelte';
</script>

<TableFiche vide={affaires.length === 0} messageVide={$t('Aucun dossier.')}>
	<svelte:fragment slot="entetes">
		<th>{$t('N°')}</th>
		<th>{$t('Dossier')}</th>
		{#if !sansLot}<th>{$t('Lot')}</th>{/if}
		<th>{$t('État')}</th>
		<th>{$t('Ouvert le')}</th>
		<th>{$t('Clos le')}</th>
		<th>{$t('Auteur')}</th>
	</svelte:fragment>
	{#each affaires as a (a.id)}
		<tr>
			<td class="numero"><a href={lienTicket(a.id)}>{a.numero}</a></td>
			<td><a href={lienTicket(a.id)}>{a.titre}</a></td>
			{#if !sansLot}<td>{a.lot_nom ?? '—'}</td>{/if}
			<td>
				<Badge teinte={a.close ? 'badge-gray' : 'badge-blue'} compact>{a.etat_libelle}</Badge>
			</td>
			<td>{fmtDate(a.cree_le)}</td>
			<td>{fmtDate(a.ferme_le)}</td>
			<td><PersonneFiche personne={a.auteur} /></td>
		</tr>
	{/each}
</TableFiche>

<style>
	.numero {
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
</style>

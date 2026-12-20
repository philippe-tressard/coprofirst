<!--
  Les DOSSIERS d'une fiche du conseil (#3780) : ceux que la personne a ouverts, ou ceux
  qui portent sur le lot. Le serveur ne rend que ceux que le lecteur peut lire
  (`ticket_visible`) ; le titre mène au dossier.
-->
<script lang="ts">
	import type { AffaireFiche } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lienTicket } from '#lib/tickets.ts';

	export let affaires: AffaireFiche[];
	/** Sur la fiche d'un lot : la colonne « Lot » ne dirait que lui. */
	export let sansLot = false;
</script>

{#if affaires.length === 0}
	<p class="muted">{$t('Aucun dossier.')}</p>
{:else}
	<div class="table-wrap">
		<table class="table">
			<thead>
				<tr>
					<th>{$t('N°')}</th>
					<th>{$t('Dossier')}</th>
					{#if !sansLot}<th>{$t('Lot')}</th>{/if}
					<th>{$t('État')}</th>
					<th>{$t('Ouvert le')}</th>
					<th>{$t('Clos le')}</th>
					<th>{$t('Auteur')}</th>
				</tr>
			</thead>
			<tbody>
				{#each affaires as a (a.id)}
					<tr>
						<td class="numero">{a.numero}</td>
						<td><a href={lienTicket(a.id)}>{a.titre}</a></td>
						{#if !sansLot}<td>{a.lot_nom ?? '—'}</td>{/if}
						<td>
							<Badge teinte={a.close ? 'badge-gray' : 'badge-blue'} compact>{a.etat_libelle}</Badge>
						</td>
						<td>{fmtDate(a.cree_le)}</td>
						<td>{fmtDate(a.ferme_le)}</td>
						<td>{a.auteur_nom}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}

<style>
	.numero {
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
</style>

<!--  Les MANDATS DE GESTION d'une fiche du conseil (#3780) : qui gère quel lot, pour qui.  -->
<script lang="ts">
	import type { MandatFiche } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { versFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import PersonneFiche from './PersonneFiche.svelte';

	export let mandats: MandatFiche[];
	export let sansLot = false;
</script>

{#if mandats.length === 0}
	<p class="muted">{$t('Aucun mandat de gestion.')}</p>
{:else}
	<div class="table-wrap">
		<table class="table">
			<thead>
				<tr>
					{#if !sansLot}<th>{$t('Lot')}</th>{/if}
					<th>{$t('Mandataire')}</th>
					<th>{$t('Pour')}</th>
					<th>{$t('Période')}</th>
					<th>{$t('État')}</th>
				</tr>
			</thead>
			<tbody>
				{#each mandats as m (m.id)}
					<tr>
						{#if !sansLot}
							<td><a href={versFiche($lieu.url, 'lot', m.lot_id)}>{m.lot_nom}</a></td>
						{/if}
						<td><PersonneFiche personne={m.mandataire} coordonnees /></td>
						<td><PersonneFiche personne={m.bailleur} /></td>
						<td>{fmtDate(m.date_debut)}{SEPARATEUR.fleche}{fmtDate(m.date_fin)}</td>
						<td>
							<Badge teinte={m.actif ? 'badge-green' : 'badge-gray'} compact>
								{m.actif ? $t('En cours') : $t('Terminé')}
							</Badge>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}

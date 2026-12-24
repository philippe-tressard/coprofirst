<!--
  Les LOTS d'une personne sur sa fiche — inscrite ou sans compte (#3780, #3972) : le lot et
  sa situation, le lien qu'elle y a, qui l'occupe en location, et à qui il est quand il n'est
  pas à elle seule.
-->
<script lang="ts">
	import type { LotDeLaPersonne } from '#lib/api/index.ts';
	import { versFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import PersonnesFiche from './PersonnesFiche.svelte';
	import TableFiche from './TableFiche.svelte';

	export let lots: LotDeLaPersonne[];

	/** À qui est le lot : la colonne ne paraît que s'il n'est pas à la personne seule. */
	$: avecCopro = lots.some((lot) => lot.coproprietaires.length > 0);
</script>

<TableFiche vide={lots.length === 0} messageVide={$t('Aucun lot rattaché.')}>
	<svelte:fragment slot="entetes">
		<th>{$t('Lot')}</th>
		<th>{$t('Nature')}</th>
		<th>{$t('Situation')}</th>
		<th>{$t('Lien')}</th>
		<th>{$t('Occupant')}</th>
		{#if avecCopro}<th>{$t('Copropriétaire')}</th>{/if}
	</svelte:fragment>
	{#each lots as lot (lot.id)}
		<tr>
			<td><a href={versFiche($lieu.url, 'lot', lot.id)}>{lot.nom_du_lot}</a></td>
			<td>{lot.libelle_type_complet}</td>
			<td>
				{[lot.batiment_situation, lot.etage_libelle_complet].filter(Boolean).join(SEPARATEUR.point)}
			</td>
			<td>{lot.type_lien_libelle}</td>
			<td>
				<PersonnesFiche personnes={lot.occupants} />
			</td>
			{#if avecCopro}
				<td>
					<PersonnesFiche personnes={lot.coproprietaires} />
				</td>
			{/if}
		</tr>
	{/each}
</TableFiche>

<!--
  La PARTICIPATION d'une personne sur sa fiche du conseil (#3780) : une sous-section par
  nature (#3840) — les sondages votés, les idées proposées, les petites annonces —, toujours
  les trois et dans cet ordre, chacune avec son compte ; une nature absente le dit. Le titre
  mène à l'objet, par le lien que le serveur sert (`fiches_participation`). Le sens d'un
  vote n'est pas servi. Le PDF suit la même découpe (`fiches_pdf._participation`).
-->
<script lang="ts">
	import type { ElementParticipation, Participation } from '#lib/api/index.ts';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import TableFiche from './TableFiche.svelte';

	export let participation: Participation;

	let natures: { cle: string; intitule: string; vide: string; liste: ElementParticipation[] }[];
	$: natures = [
		{
			cle: 'sondages',
			intitule: $t('Sondages votés ({n})', { n: fmtNombre(participation.sondages_votes) }),
			vide: $t('Aucun sondage voté.'),
			liste: participation.sondages,
		},
		{
			cle: 'idees',
			intitule: $t('Idées proposées ({n})', { n: fmtNombre(participation.idees) }),
			vide: $t('Aucune idée proposée.'),
			liste: participation.liste_idees,
		},
		{
			cle: 'annonces',
			intitule: $t('Petites annonces ({n})', { n: fmtNombre(participation.annonces) }),
			vide: $t('Aucune petite annonce.'),
			liste: participation.liste_annonces,
		},
	];
</script>

{#each natures as nature (nature.cle)}
	<TableFiche vide={nature.liste.length === 0} messageVide={nature.vide} intitule={nature.intitule}>
		<svelte:fragment slot="entetes">
			<th>{$t('Titre')}</th>
			<th>{$t('Date')}</th>
		</svelte:fragment>
		{#each nature.liste as element (element.id)}
			<tr>
				<td><a href={element.lien}>{element.titre}</a></td>
				<td class="date">{fmtDate(element.date)}</td>
			</tr>
		{/each}
	</TableFiche>
	{#if nature.cle === 'sondages'}
		<p class="muted note">{$t('Le sens des votes n’est jamais consulté.')}</p>
	{/if}
{/each}

<style>
	.date {
		width: 1%;
		white-space: nowrap;
	}
	.note {
		margin: 0.6rem 0 0;
		font-size: var(--fs-sm);
	}
</style>

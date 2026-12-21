<!--
  La PARTICIPATION d'une personne sur sa fiche du conseil (#3780) : chaque sondage voté,
  chaque idée proposée, chaque petite annonce, avec sa date ; le titre mène à l'objet, par
  le lien que le serveur sert (`fiches_participation`). Le sens d'un vote n'est pas servi.
-->
<script lang="ts">
	import type { ElementParticipation, Participation } from '#lib/api/index.ts';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import TableFiche from './TableFiche.svelte';

	export let participation: Participation;

	let lignes: { genre: string; element: ElementParticipation }[];
	$: lignes = [
		...participation.sondages.map((element) => ({
			genre: $t('Sondages auxquels la personne a voté'),
			element,
		})),
		...participation.liste_idees.map((element) => ({ genre: $t('Idées proposées'), element })),
		...participation.liste_annonces.map((element) => ({
			genre: $t('Petites annonces'),
			element,
		})),
	];
</script>

<TableFiche vide={lignes.length === 0} messageVide={$t('Aucune participation.')} suite>
	<svelte:fragment slot="entetes">
		<th>{$t('Participation')}</th>
		<th>{$t('Titre')}</th>
		<th>{$t('Date')}</th>
	</svelte:fragment>
	{#each lignes as l (l.element.lien)}
		<tr>
			<td>{l.genre}</td>
			<td><a href={l.element.lien}>{l.element.titre}</a></td>
			<td>{fmtDate(l.element.date)}</td>
		</tr>
	{/each}
</TableFiche>

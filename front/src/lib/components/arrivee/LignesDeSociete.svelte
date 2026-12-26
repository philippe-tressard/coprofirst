<!--
  Les lots que le fichier du syndic met au nom de la société déclarée (#4130). Le nom d'une
  société est public : ces lots se proposent, le nom du fichier à côté, et aucun n'est coché
  d'avance — c'est le conseil qui confirme.
-->
<script lang="ts">
	import type { LigneDeSociete } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { basculerDans } from '#lib/utils.ts';

	export let lignes: LigneDeSociete[];
	export let retenues: Set<number>;

	//  La société corrigée propose d'autres lots : une case qui ne se voit plus ne part pas.
	$: garderLesProposees(lignes);
	function garderLesProposees(proposees: LigneDeSociete[]) {
		const vues = proposees.map((l) => l.import_id).filter((id) => retenues.has(id));
		if (vues.length !== retenues.size) retenues = new Set(vues);
	}
</script>

{#if lignes.length}
	<div class="lignes" role="group" aria-label={$t('Lots au nom de la société déclarée')}>
		<p>
			{$t(
				'Le fichier du syndic met ces lots au nom de cette société. Cochez ceux qui sont à cette personne :',
			)}
		</p>
		{#each lignes as l (l.import_id)}
			<label class="case">
				<input
					type="checkbox"
					checked={retenues.has(l.import_id)}
					on:change={() => (retenues = basculerDans(retenues, l.import_id))}
				/>
				<span>{l.nom_du_lot}{SEPARATEUR.tiret}{l.nom_du_fichier}</span>
			</label>
		{/each}
	</div>
{/if}

<style>
	.lignes {
		display: grid;
		gap: 0.6rem;
		margin: 0.75rem 0;
	}
	.lignes p {
		margin: 0;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
</style>

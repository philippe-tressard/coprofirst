<!--
  Des lots du fichier du syndic proposés au conseil pour un compte : au nom de la société
  déclarée (#4130), ou à son seul nom de famille (`LotsDuNom`). Le nom du fichier est à côté, et
  aucun n'est coché d'avance — c'est le conseil qui confirme.
-->
<script lang="ts">
	import type { LigneProposee } from '#lib/api/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { basculerDans } from '#lib/utils.ts';

	export let lignes: LigneProposee[];
	export let retenues: Set<number>;
	/** Pourquoi ces lots-là : le nom du groupe de cases, et la phrase qui le précède. */
	export let intitule: string;
	export let phrase: string;

	//  Une réponse corrigée propose d'autres lots : une case qui ne se voit plus ne part pas.
	$: garderLesProposees(lignes);
	function garderLesProposees(proposees: LigneProposee[]) {
		const vues = proposees.map((l) => l.import_id).filter((id) => retenues.has(id));
		if (vues.length !== retenues.size) retenues = new Set(vues);
	}
</script>

{#if lignes.length}
	<div class="lignes" role="group" aria-label={intitule}>
		<p>{phrase}</p>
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

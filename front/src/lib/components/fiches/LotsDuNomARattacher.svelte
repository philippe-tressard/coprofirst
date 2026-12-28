<!--
  Sur la fiche d'une personne, sous ses lots : ceux que son nom ne suffit pas à lui attribuer,
  et le bouton qui les lui rattache (#4231). Rien ne s'affiche quand il n'y en a pas.
-->
<script lang="ts">
	import { arrivees, type LotsAuNom } from '#lib/api/index.ts';
	import LotsDuNom from '#lib/components/arrivee/LotsDuNom.svelte';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { signalerListePerimee } from '#lib/lots-perimes.ts';

	export let compteId: number;
	/** Les lots de la fiche ont changé : la relire. */
	export let onRattaches: () => void = () => {};

	let proposition: LotsAuNom | null = null;
	let retenus: Set<number> | null = null;
	let enCours = false;

	async function rattacher(ids: number[]) {
		enCours = true;
		const fait = await tenter(async () => {
			proposition = await arrivees.confirmerLotsDuNom(compteId, ids).catch((e) => {
				signalerListePerimee(e);
				throw e;
			});
		}, $t('Lots rattachés à ce compte.'));
		enCours = false;
		if (fait) onRattaches();
	}
</script>

<LotsDuNom {compteId} bind:proposition bind:retenus />
{#if proposition?.lignes.length}
	<button
		type="button"
		class="btn btn-xs btn-primary"
		disabled={enCours || !retenus?.size}
		on:click={() => rattacher([...(retenus ?? [])])}
	>
		{$t('Rattacher ces lots')}
	</button>
{/if}

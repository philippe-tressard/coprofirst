<!--
  Les VENTES d'un lot, sur sa fiche (#4129) : celles qui sont enregistrées, le geste qui en
  enregistre une, et l'annulation tant que rien n'a changé depuis — le serveur dit si elle
  reste possible, et sinon pourquoi. `change` : la fiche entière est à relire.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { ventes as api, type VenteFiche } from '#lib/api/index.ts';
	import { confirmerPuis } from '#lib/confirmation.ts';
	import { fmtDate } from '#lib/date.ts';
	import { ACHETEUR } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { retirerDeLAdresse } from '#lib/parametres-adresse.ts';
	import AcheteurAttendu from './AcheteurAttendu.svelte';
	import FormulaireVente from './FormulaireVente.svelte';
	import TableFiche from './TableFiche.svelte';

	export let lotId: number;
	export let ventes: VenteFiche[];
	/** Le compte qui dit avoir acheté ce lot (#4130) : la vente s'ouvre avec ses réponses. */
	export let acheteurId: number | null = null;

	const dispatch = createEventDispatcher<{ change: void }>();
	let saisie = acheteurId !== null;

	const annuler = (v: VenteFiche) =>
		confirmerPuis(
			{
				titre: $t('Annuler la vente'),
				message: $t(
					'Le lot, les baux, les badges et les comptes reviennent à leur état d’avant la vente. Un badge confié à une personne extérieure ne lui est pas rendu. Les personnes concernées sont prévenues.',
				),
				libelleConfirmer: $t('Annuler la vente'),
				libelleAnnuler: $t('Garder la vente'),
				danger: true,
			},
			$t('Vente annulée'),
			async () => {
				await api.annuler(v.id);
				dispatch('change');
			},
		);

	//  Enregistrée ou annulée : recharger la fiche ne rouvre pas la même vente.
	function refermer() {
		saisie = false;
		acheteurId = null;
		retirerDeLAdresse(ACHETEUR);
	}
	function enregistree() {
		refermer();
		dispatch('change');
	}
</script>

<TableFiche vide={ventes.length === 0} messageVide={$t('Aucune vente enregistrée.')}>
	<svelte:fragment slot="entetes">
		<th>{$t('Date de la vente')}</th>
		<th>{$t('Lots')}</th>
		<th>{$t('Vendeur')}</th>
		<th>{$t('Acheteur')}</th>
		<th>{$t('À récupérer')}</th>
		<th>{$t('Annulation')}</th>
	</svelte:fragment>
	{#each ventes as v (v.id)}
		<tr>
			<td>{fmtDate(v.date_vente)}</td>
			<td>{v.lots.join(', ')}</td>
			<td>{v.vendeurs.join(', ') || '—'}</td>
			<td>{v.acheteurs.join(', ') || '—'}</td>
			<td>
				{#each v.a_reprendre as badge (badge)}<div>{badge}</div>{:else}—{/each}
			</td>
			<td>
				{#if v.annulable}
					<button type="button" class="btn btn-xs btn-outline" on:click={() => annuler(v)}>
						{$t('Annuler la vente')}
					</button>
				{:else}
					<span class="muted">{v.motif}</span>
				{/if}
			</td>
		</tr>
	{/each}
</TableFiche>
{#each ventes.filter((v) => v.sans_compte.length) as v (v.id)}
	<AcheteurAttendu vente={v} on:change />
{/each}

{#if saisie}
	<FormulaireVente {lotId} {acheteurId} on:annuler={refermer} on:enregistree={enregistree} />
{:else}
	<button type="button" class="btn btn-sm btn-primary geste" on:click={() => (saisie = true)}>
		{$t('Enregistrer une vente')}
	</button>
{/if}

<style>
	.geste {
		margin-top: 0.75rem;
	}
</style>

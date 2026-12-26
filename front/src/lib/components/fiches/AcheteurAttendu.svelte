<!--
  L'acheteur noté par son nom, sans compte reconnu (#4129) : le texte à lui remettre, puisque
  le site ne peut pas lui écrire, et le geste qui dit quel compte est le sien. Le texte est
  celui du serveur, dans les deux langues. `change` : la fiche est à relire.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { ventes as api, type LigneRecherche, type VenteFiche } from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { confirmerPuis } from '#lib/confirmation.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { copierTexte } from '#lib/presse-papiers.ts';
	import { comptesDuSite } from '#lib/vente.ts';
	import ChoixCompte from './ChoixCompte.svelte';
	import CorrigerNomAttendu from './CorrigerNomAttendu.svelte';

	export let vente: VenteFiche;

	const dispatch = createEventDispatcher<{ change: void }>();
	let ouvert: number | null = null;
	let corrige: number | null = null;
	let comptes: LigneRecherche[] = [];
	let erreur = '';

	async function chercher(partieId: number) {
		ouvert = partieId;
		erreur = '';
		try {
			comptes = await comptesDuSite();
		} catch (e) {
			erreur = messageErreur(e, $t('Les comptes n’ont pas pu être lus.'));
		}
	}

	const proposer = (partie: { id: number; nom: string }, compte: LigneRecherche) =>
		confirmerPuis(
			{
				titre: $t('Confirmer l’acheteur'),
				message: $t(
					'{compte} est bien l’acheteur noté « {nom} » ? Ce compte devient copropriétaire des lots de la vente, et le nom noté est effacé.',
					{ compte: compte.titre, nom: partie.nom },
				),
				libelleConfirmer: $t('C’est l’acheteur'),
			},
			$t('Acheteur reconnu'),
			async () => {
				await api.confirmerAcheteur(vente.id, partie.id, compte.id);
				dispatch('change');
			},
		);

	async function copier(texte: string) {
		if (await copierTexte(texte)) toast('success', $t('Texte copié'));
		else toast('error', $t('Copie impossible'));
	}
</script>

<div class="attendu">
	{#each vente.sans_compte as partie (partie.id)}
		<p>
			<PhraseBalisee phrase={$t('{nom} n’a pas de compte reconnu.')} gras={{ nom: partie.nom }} />
		</p>
		{#if ouvert === partie.id}
			<EtatListe compact {erreur} />
			<ChoixCompte
				id="acheteur-attendu-{partie.id}"
				{comptes}
				on:choisir={(e) => proposer(partie, e.detail)}
			/>
		{:else if corrige === partie.id}
			<CorrigerNomAttendu
				venteId={vente.id}
				{partie}
				on:annule={() => (corrige = null)}
				on:change={() => {
					corrige = null;
					dispatch('change');
				}}
			/>
		{:else}
			<div class="gestes">
				<button type="button" class="btn btn-xs btn-outline" on:click={() => chercher(partie.id)}>
					{$t('Choisir son compte')}
				</button>
				<button type="button" class="btn btn-xs btn-outline" on:click={() => (corrige = partie.id)}>
					{$t('Corriger ou effacer le nom')}
				</button>
			</div>
		{/if}
	{/each}
	{#if vente.a_remettre}
		{@const { fr, en } = vente.a_remettre}
		<p class="remise">
			{$t(
				'Le site ne peut pas lui écrire. Remettez-lui ce texte dans le mois, avec les documents d’arrivée.',
			)}
		</p>
		<div class="gestes">
			<button type="button" class="btn btn-xs btn-outline" on:click={() => copier(fr)}>
				{$t('Copier le texte français')}
			</button>
			<button type="button" class="btn btn-xs btn-outline" on:click={() => copier(en)}>
				{$t('Copier le texte anglais')}
			</button>
		</div>
	{:else}
		<p class="remise">
			{$t(
				'Le texte à lui remettre a besoin de l’adresse où exercer ses droits. L’administrateur la renseigne dans Admin › Légal.',
			)}
		</p>
	{/if}
</div>

<style>
	.attendu {
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		padding: 0.75rem 0.85rem;
		margin-top: 0.75rem;
	}
	.attendu p {
		font-size: var(--fs-sm);
		margin: 0 0 0.5rem;
	}
	.attendu .remise {
		margin-top: 0.75rem;
	}
	.gestes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
</style>

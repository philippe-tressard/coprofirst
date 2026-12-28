<!--
  « Arrivée ou achat », sur la fiche d'une personne (#4130) : ce qu'elle a déclaré, et ce que le
  conseil en fait — enregistrer la vente ou préparer le bail, ses réponses déjà reprises —, bien
  par bien. Un bail ou une vente règle son bien tout seul ; « Traité » sert au reste. Le dernier
  bien réglé efface la date, les biens et l'achat à plusieurs.
-->
<script lang="ts">
	import { arrivees, type ArriveeDuConseil } from '#lib/api/index.ts';
	import { nomDuBien } from '#lib/arrivee-declaree.ts';
	import ArriveeDuCompte from '#lib/components/arrivee/ArriveeDuCompte.svelte';
	import LignesDeSociete from '#lib/components/arrivee/LignesDeSociete.svelte';
	import { tenter } from '#lib/erreurs.ts';
	import { lienDuBail, lienDeVente } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { apresListePerimee, signalerListePerimee } from '#lib/lots-perimes.ts';
	import { onMount } from 'svelte';

	export let compteId: number;
	export let statut: string;
	export let actif: boolean;

	let arrivee: ArriveeDuConseil | null = null;
	let retenues = new Set<number>();
	let enCours = false;

	$: ouverte = !!arrivee?.renseignee && !arrivee.traitee;
	$: restants = ouverte ? (arrivee?.biens.filter((b) => !b.traite) ?? []) : [];
	$: locataire = statut === 'locataire';

	//  Les lots de la société ont changé : relire les réponses qui les portent (#4297).
	onMount(() =>
		apresListePerimee(async () => {
			await tenter(async () => {
				arrivee = await arrivees.lire(compteId);
			});
		}),
	);

	async function faire(geste: () => Promise<ArriveeDuConseil>, succes: string) {
		enCours = true;
		await tenter(async () => {
			arrivee = await geste();
		}, succes);
		enCours = false;
	}
	const traiter = (bienId: number | null) =>
		faire(() => arrivees.traiter(compteId, bienId), $t('Noté comme traité'));
</script>

<ArriveeDuCompte {compteId} {statut} modifiable={actif} bind:arrivee />

{#if restants.length}
	<ul class="biens">
		{#each restants as b (b.id)}
			<li>
				<strong>{[nomDuBien(b.nature, $t), b.numero].filter(Boolean).join(' ')}</strong>
				<div class="gestes">
					{#each actif ? b.lots : [] as lot (lot.id)}
						<a
							class="btn btn-xs btn-primary"
							href={locataire ? lienDuBail(compteId, lot.id) : lienDeVente(compteId, lot.id)}
						>
							{locataire
								? $t('Préparer le bail : {lot}', { lot: lot.nom_du_lot })
								: $t('Enregistrer la vente : {lot}', { lot: lot.nom_du_lot })}
						</a>
					{:else}
						{#if !actif}
							<span class="muted">{$t('Compte fermé ou en attente : rien à enregistrer.')}</span>
						{:else if locataire}
							<a class="btn btn-xs btn-primary" href={lienDuBail(compteId)}>
								{$t('Préparer le bail')}
							</a>
						{:else}
							<span class="muted">
								{$t('Lot à retrouver : la vente s’enregistre sur sa fiche.')}
							</span>
						{/if}
					{/each}
					<button
						type="button"
						class="btn btn-xs btn-outline"
						disabled={enCours}
						on:click={() => traiter(b.id)}
					>
						{$t('Traité')}
					</button>
				</div>
			</li>
		{/each}
	</ul>
{:else if ouverte && (arrivee?.achat || arrivee?.emmenage)}
	<div class="gestes seuls">
		{#if locataire && actif}
			<a class="btn btn-xs btn-primary" href={lienDuBail(compteId)}>{$t('Préparer le bail')}</a>
		{/if}
		<button
			type="button"
			class="btn btn-xs btn-outline"
			disabled={enCours}
			on:click={() => traiter(null)}
		>
			{$t('Traité')}
		</button>
	</div>
{/if}

{#if actif && arrivee?.lignes_de_la_societe.length}
	<LignesDeSociete lignes={arrivee.lignes_de_la_societe} bind:retenues />
	<button
		type="button"
		class="btn btn-xs btn-primary"
		disabled={enCours || !retenues.size}
		on:click={() =>
			faire(
				() =>
					arrivees.confirmerSociete(compteId, [...retenues]).catch((e) => {
						signalerListePerimee(e);
						throw e;
					}),
				$t('Lots de la société rattachés à ce compte.'),
			)}
	>
		{$t('Rattacher ces lots')}
	</button>
{/if}

<style>
	.biens {
		list-style: none;
		margin: 0.9rem 0 0;
		padding: 0;
		display: grid;
		gap: 0.75rem;
	}
	.gestes {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
		margin-top: 0.35rem;
	}
	.seuls {
		margin-top: 0.9rem;
	}
</style>

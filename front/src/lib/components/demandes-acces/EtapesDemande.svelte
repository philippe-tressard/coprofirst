<!--
  Les étapes d'une demande de badge (#4370), dans l'ordre du serveur : ce qui est fait, par qui
  et quand ; l'étape à faire, ouverte ; ce qui suivra. L'ordre est imposé — on ne facture pas un
  badge qui n'est pas remis.
-->
<script lang="ts">
	import { demandesAcces, type DemandeDetail, type EtapeDemande } from '#lib/api/index.ts';
	import Icon from '#lib/components/Icon.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { titreEtape } from '#lib/demandes-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { siteNomStore } from '#lib/stores/pageConfig.ts';
	import EtapeAffectation from './EtapeAffectation.svelte';
	import EtapeAncien from './EtapeAncien.svelte';
	import EtapeFacturation from './EtapeFacturation.svelte';
	import EtapeRemise from './EtapeRemise.svelte';
	import EtapeSite from './EtapeSite.svelte';
	import EtapeStock from './EtapeStock.svelte';

	export let demande: DemandeDetail;
	export let enCours = false;
	/** Joue un geste et rend `true` s'il a abouti — l'erreur est déjà dite. */
	export let faire: (action: () => Promise<DemandeDetail>, annonce: string) => Promise<boolean>;
	/** « Plus tard » : la carte se replie, rien n'est perdu de ce qui est fait. */
	export let onPlusTard: () => void;
	export let onAjouterAuStock: () => void;

	/** Une étape faite que l'on refait tant que la suivante attend : le code, la remise. */
	let reprise: EtapeDemande | null = null;

	$: courante = reprise ?? demande.etape;

	async function jouer(action: () => Promise<DemandeDetail>, annonce: string) {
		const fait = await faire(action, annonce);
		if (fait) reprise = null;
		return fait;
	}

	$: commun = {
		demande,
		enCours,
		onAnnuler: reprise ? () => (reprise = null) : onPlusTard,
		libelleAnnuler: reprise ? $t('Annuler') : $t('Plus tard'),
	};
</script>

<ol class="etapes">
	{#each demande.etapes as e, rang (e.cle)}
		{@const ouverte = e.cle === courante}
		<li class="etape" class:faite={!!e.fait_le} aria-current={ouverte ? 'step' : undefined}>
			<span class="rang" aria-hidden="true">
				{#if e.fait_le}<Icon name="check" size={14} />{:else}{rang + 1}{/if}
			</span>
			<div class="contenu">
				<h4 class="titre">{titreEtape(e.cle, demande, $t, $siteNomStore)}</h4>
				{#if e.fait_le}
					<p class="text-muted-sm">
						{$t('Fait le {date}', { date: fmtDate(e.fait_le) })}
						{#if e.fait_par}{SEPARATEUR.point}{e.fait_par}{/if}
						{#if e.cle === 'stock' && demande.codes.length}
							{SEPARATEUR.point}{demande.codes.join(', ')}
						{:else if e.cle === 'ancien' && demande.anciens.length}
							{SEPARATEUR.point}{demande.anciens.map((b) => b.code).join(', ')}
						{/if}
					</p>
				{/if}
				{#if ouverte}
					{#if e.cle === 'ancien'}
						<EtapeAncien
							{...commun}
							onValider={(ids) =>
								jouer(
									() => demandesAcces.desactiverAnciens(demande.id, ids),
									demande.quantite > 1
										? $t('Les anciens badges sont désactivés')
										: $t('L’ancien badge est désactivé'),
								)}
						/>
					{:else if e.cle === 'stock'}
						<!--  Un stock qui vient de changer se repropose : le choix d'avant ne vaut plus. -->
						{#key demande.disponibles.join()}
							<EtapeStock
								{...commun}
								onAjouter={onAjouterAuStock}
								onValider={(codes) =>
									jouer(
										() => demandesAcces.prendre(demande.id, codes),
										$t('Pris pour cette demande : {codes}', { codes: codes.join(', ') }),
									)}
							/>
						{/key}
					{:else if e.cle === 'affectation'}
						<EtapeAffectation
							{...commun}
							onChangerDeCode={() => (reprise = 'stock')}
							onValider={() =>
								jouer(
									() => demandesAcces.affecter(demande.id),
									$t('Affecté dans {site}', { site: $siteNomStore }),
								)}
						/>
					{:else if e.cle === 'site'}
						<EtapeSite
							{...commun}
							onValider={() => jouer(() => demandesAcces.programmer(demande.id), $t('C’est noté'))}
						/>
					{:else if e.cle === 'remise'}
						<EtapeRemise
							{...commun}
							onValider={(remise) =>
								jouer(() => demandesAcces.remettre(demande.id, remise), $t('Remise enregistrée'))}
						/>
					{:else}
						<EtapeFacturation
							{...commun}
							onCorrigerLaRemise={() => (reprise = 'remise')}
							onValider={(montant, sansEnvoi) =>
								jouer(
									() => demandesAcces.facturer(demande.id, montant, sansEnvoi),
									$t('Demande terminée'),
								)}
						/>
					{/if}
				{/if}
			</div>
		</li>
	{/each}
</ol>

<style>
	.etapes {
		list-style: none;
		margin: 0.75rem 0;
		padding: 0;
	}
	.etape {
		display: flex;
		gap: 0.6rem;
		padding: 0.45rem 0;
	}
	.etape + .etape {
		border-top: 1px solid var(--color-border);
	}
	.rang {
		flex: 0 0 1.6rem;
		height: 1.6rem;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		border: 1px solid var(--color-border-champ);
		border-radius: 50%;
		font-size: var(--fs-sm);
		font-weight: 600;
		color: var(--color-text-muted);
	}
	.faite .rang {
		border-color: var(--color-success);
		color: var(--color-success);
	}
	[aria-current='step'] > .rang {
		border-color: var(--color-primary-plein);
		background: var(--color-primary-plein);
		color: var(--color-sur-plein);
	}
	.contenu {
		flex: 1;
		min-width: 0;
	}
	.titre {
		margin: 0.15rem 0 0;
		font-size: var(--fs-md);
		font-weight: 500;
	}
	[aria-current='step'] .titre {
		font-weight: 600;
		margin-bottom: 0.5rem;
	}
	.contenu :global(p.text-muted-sm) {
		margin: 0.1rem 0 0;
	}
</style>

<!--
  Admin › Badges et télécommandes (#4370) : ce que le syndic facture, où un badge se programme,
  et quand proposer d'en commander. Les prix servent à la facturation, à l'annonce faite au
  demandeur et à la FAQ : ils ne s'écrivent qu'ici.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { stockBadges, type ReglagesBadges } from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import SectionFormulaire from '#lib/components/SectionFormulaire.svelte';
	import { centimesDepuis, eurosDepuis } from '#lib/demandes-acces.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { siteNomStore } from '#lib/stores/pageConfig.ts';

	let reglages: ReglagesBadges | null = null;
	let erreur = '';
	let enCours = false;
	let euros: { vigik: number | null; telecommande: number | null } = {
		vigik: null,
		telecommande: null,
	};
	let seuil: number | null = null;

	function charger(lus: ReglagesBadges) {
		reglages = lus;
		euros = {
			vigik: eurosDepuis(lus.prix_vigik_centimes),
			telecommande: eurosDepuis(lus.prix_telecommande_centimes),
		};
		seuil = lus.seuil;
	}

	onMount(async () => {
		try {
			charger(await stockBadges.reglages());
		} catch (e) {
			erreur = messageErreur(e);
		}
	});

	async function enregistrer() {
		if (!reglages || seuil === null) return;
		const corps: ReglagesBadges = {
			...reglages,
			prix_vigik_centimes: centimesDepuis(euros.vigik),
			prix_telecommande_centimes: centimesDepuis(euros.telecommande),
			seuil,
		};
		enCours = true;
		await tenter(async () => charger(await stockBadges.regler(corps)), $t('Réglages enregistrés'));
		enCours = false;
	}
</script>

<svelte:head><title>{$t('Admin — Badges et télécommandes')} — {$siteNomStore}</title></svelte:head>

{#if !reglages}
	<EtatListe chargement={!erreur} {erreur} titreErreur={$t('Impossible d’afficher les réglages')} />
{:else}
	<section class="card config-section">
		<h2 class="config-section-title">
			<Icon name="key-round" size={17} />{$t('Badges et télécommandes')}
		</h2>
		<form on:submit|preventDefault={enregistrer}>
			<SectionFormulaire premiere titre={$t('Badge Vigik')}>
				<div class="form-grid largeur-saisie">
					<label class="field champ-court">
						{$t('Prix facturé (€)')}
						<input
							type="number"
							min="0"
							max="1000"
							step="0.01"
							inputmode="decimal"
							bind:value={euros.vigik}
						/>
					</label>
					<label class="field">
						{$t('Site où il se programme')}
						<input
							type="text"
							maxlength="200"
							bind:value={reglages.site_vigik}
							placeholder={$t('Aucun pour l’instant')}
						/>
						<span class="aide">
							{$t('Vide : la demande dit « Programmer le Vigik ».')}
						</span>
					</label>
				</div>
				<ChoixPastilles
					options={[
						{ val: 'par_batiment', label: $t('Un par bâtiment') },
						{ val: 'commun', label: $t('Commun à toute la copropriété') },
					]}
					bind:valeur={reglages.stock_vigik}
					tous={false}
					defilante={false}
					radio="stock-vigik"
					libelle={$t('Stock')}
					libelleVisible
				/>
			</SectionFormulaire>
			<SectionFormulaire titre={$t('Télécommande')}>
				<div class="form-grid largeur-saisie">
					<label class="field champ-court">
						{$t('Prix facturé (€)')}
						<input
							type="number"
							min="0"
							max="1000"
							step="0.01"
							inputmode="decimal"
							bind:value={euros.telecommande}
						/>
					</label>
					<label class="field">
						{$t('Site où elle se programme')}
						<input
							type="text"
							maxlength="200"
							bind:value={reglages.site_telecommande}
							placeholder={$t('Intratone, par exemple')}
						/>
						<span class="aide">
							{$t(
								'Un nom, ou son adresse pour l’ouvrir depuis la demande. Les deux conviennent : « Intratone https://… ».',
							)}
						</span>
					</label>
				</div>
			</SectionFormulaire>
			<SectionFormulaire titre={$t('Commander')}>
				<label class="field champ-court">
					<span>
						{$t('Prévenir le conseil quand il en reste')}<EtoileRequis vide={seuil === null} />
					</span>
					<input type="number" min="0" max="50" required bind:value={seuil} />
					<span class="aide">
						{$t(
							'Une seule fois par stock, jusqu’à ce qu’il remonte. Le courriel au syndic ne part jamais tout seul.',
						)}
					</span>
				</label>
			</SectionFormulaire>
			<div class="form-actions largeur-saisie">
				<button class="btn btn-primary" type="submit" disabled={enCours}>
					{enCours ? $t('Enregistrement…') : $t('Enregistrer')}
				</button>
			</div>
		</form>
	</section>
{/if}

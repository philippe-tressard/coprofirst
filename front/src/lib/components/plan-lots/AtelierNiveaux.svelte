<!--
  Admin › Copropriété › Lots — **les niveaux du plan des lots** (#3931) : choisir un niveau, en
  créer un (vide ou copié d'un autre étage), le supprimer, lire les contrôles. Le dessin lui-même
  est dans `EditeurNiveau`, chargé quand un niveau s'ouvre.

  Le dessin demande une souris et de la place : sous 768 px, l'écran le dit et garde les
  contrôles. Changer de niveau avec des changements en attente demande confirmation.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import {
		plan as planApi,
		type AlertePlan,
		type AtelierNiveau,
		type ControlesPlan as Controles,
		type NiveauResume,
	} from '#lib/api/index.ts';
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { SUPPRESSION, confirmer } from '#lib/confirmation.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { abandonConfirme } from '#lib/plan/quitter.ts';
	import { nombreOuNull } from '#lib/utils.ts';
	import ControlesPlan from './ControlesPlan.svelte';

	export let batiments: { id: number; libelle: string }[];

	let niveaux: NiveauResume[] = [];
	let controles: Controles | null = null;
	let chargement = true;
	let erreur = '';
	let enCours = false;

	let ouvert: AtelierNiveau | null = null;
	/** Change à chaque relecture : l'éditeur repart du niveau servi. */
	let lecture = 0;
	let modifie = false;
	let montrees = new Set<number>();

	let creation = false;
	let batiment = '';
	let etage: number | null = null;
	let modele = '';

	$: groupes = [...new Set(niveaux.map((n) => n.batiment))].map((g) => ({
		batiment: g,
		niveaux: niveaux.filter((n) => n.batiment === g),
	}));
	$: modeles = niveaux.filter((n) => String(n.batiment_id ?? '') === batiment);
	$: if (!modeles.some((n) => String(n.id) === modele)) modele = '';

	onMount(async () => {
		try {
			[niveaux, controles] = await Promise.all([planApi.niveaux(), planApi.controles()]);
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	});

	async function geste(action: () => Promise<void>, succes?: string) {
		enCours = true;
		await tenter(action, succes);
		enCours = false;
	}

	async function relireListe() {
		[niveaux, controles] = await Promise.all([planApi.niveaux(), planApi.controles()]);
	}

	/** Vrai si l'on peut quitter le niveau ouvert. */
	const quitter = async () => !modifie || (await abandonConfirme());

	async function ouvrir(id: number | null, zones: number[] = []) {
		const memeNiveau = id !== null && ouvert?.niveau.id === id;
		if (memeNiveau && zones.length) {
			montrees = new Set(zones);
			return;
		}
		if (!(await quitter())) {
			//  Le menu a déjà changé à l'écran : on lui rend le niveau ouvert.
			ouvert = ouvert && { ...ouvert };
			return;
		}
		await geste(async () => {
			ouvert = id === null ? null : await planApi.atelier(id);
			modifie = false;
			montrees = new Set(zones);
			lecture += 1;
		});
	}

	const creer = () =>
		geste(async () => {
			if (etage === null) return;
			const neuf = await planApi.creerNiveau({
				batiment_id: nombreOuNull(batiment),
				etage,
				copier_de: nombreOuNull(modele),
			});
			creation = false;
			await relireListe();
			await ouvrir(neuf.id);
		});

	async function supprimer() {
		const n = ouvert?.niveau;
		if (!n) return;
		const quoi = $t('Le niveau « {batiment}, {niveau} » et ses zones. Les lots restent.', {
			batiment: n.batiment,
			niveau: n.libelle,
		});
		if (!(await confirmer(SUPPRESSION(quoi)))) return;
		await geste(async () => {
			await planApi.supprimerNiveau(n.id);
			ouvert = null;
			modifie = false;
			await relireListe();
		}, $t('Niveau supprimé'));
	}

	function montrer(a: AlertePlan) {
		if (a.niveau_id !== null) ouvrir(a.niveau_id, a.zones);
	}

	async function ouvrirCreation() {
		if (!(await quitter())) return;
		ouvert = null;
		modifie = false;
		creation = true;
		batiment = String(batiments[0]?.id ?? '');
		etage = null;
	}
</script>

<section class="card config-section">
	<div class="config-section-entete">
		<div>
			<h2 class="config-section-title">
				<Icon name="layers" size={17} />{$t('Niveaux et zones')}
			</h2>
			<p class="config-section-intro muted">
				{$t(
					'Chaque étage se dessine à l’échelle, dans le contour de son bâtiment. Le conseil syndical lit ce plan dans son espace.',
				)}
			</p>
		</div>
		<button
			class="btn btn-outline btn-sm bureau"
			on:click={ouvrirCreation}
			disabled={enCours || creation}
		>
			<IconeAction icone="plus" />
			{$t('Nouveau niveau')}
		</button>
	</div>

	<EtatListe {chargement} {erreur} titreErreur={$t('Impossible d’afficher les niveaux')}>
		<p class="telephone muted">
			{$t('Le plan se dessine sur un ordinateur : il y faut une souris et de la place.')}
		</p>

		<div class="bureau">
			{#if creation}
				<form class="form-grid" on:submit|preventDefault={creer}>
					<div class="field">
						<label for="niveau-batiment">{$t('Bâtiment')}</label>
						<select id="niveau-batiment" bind:value={batiment}>
							{#each batiments as b (b.id)}
								<option value={String(b.id)}>{b.libelle}</option>
							{/each}
							<option value="">{$t('Commun à plusieurs bâtiments')}</option>
						</select>
					</div>
					<div class="field">
						<label for="niveau-etage">
							{$t('Étage')}<EtoileRequis vide={etage === null} />
						</label>
						<input id="niveau-etage" type="number" step="1" required bind:value={etage} />
						<p class="aide">{$t('0 pour le rez-de-chaussée, −1 pour le premier sous-sol.')}</p>
					</div>
					<div class="field">
						<label for="niveau-modele">{$t('Partir de')}</label>
						<select id="niveau-modele" bind:value={modele}>
							<option value="">{$t('Un niveau vide')}</option>
							{#each modeles as n (n.id)}
								<option value={String(n.id)}>
									{$t('Une copie : {niveau}', { niveau: n.libelle })}
								</option>
							{/each}
						</select>
					</div>
					<div class="champ-large gestes">
						<button class="btn btn-primary btn-sm" disabled={enCours || etage === null}>
							{$t('Créer le niveau')}
						</button>
						<button
							type="button"
							class="btn btn-outline btn-sm"
							disabled={enCours}
							on:click={() => (creation = false)}
						>
							{$t('Annuler')}
						</button>
					</div>
				</form>
			{:else if niveaux.length}
				<div class="field choix">
					<label for="niveau-ouvert">{$t('Niveau')}</label>
					<select
						id="niveau-ouvert"
						value={String(ouvert?.niveau.id ?? '')}
						disabled={enCours}
						on:change={(e) => ouvrir(nombreOuNull(e.currentTarget.value))}
					>
						<option value="">{$t('Choisir un niveau…')}</option>
						{#each groupes as g (g.batiment)}
							<optgroup label={g.batiment}>
								{#each g.niveaux as n (n.id)}
									<option value={String(n.id)}>
										{$t('{batiment}, {niveau}', { batiment: g.batiment, niveau: n.libelle })}
									</option>
								{/each}
							</optgroup>
						{/each}
					</select>
					{#if ouvert}
						<button class="btn btn-outline btn-sm" disabled={enCours} on:click={supprimer}>
							{$t('Supprimer ce niveau')}
						</button>
					{/if}
				</div>
			{:else}
				<p class="muted">{$t('Aucun niveau dessiné pour l’instant.')}</p>
			{/if}

			{#if ouvert}
				{#key lecture}
					<ChargementDiffere charger={() => import('./EditeurNiveau.svelte')}>
						{#snippet contenu(EditeurNiveau)}
							{#if ouvert}
								<EditeurNiveau
									atelier={ouvert}
									{montrees}
									bind:modifie
									onEnregistre={() => geste(relireListe)}
									onRelire={() => ouvrir(ouvert?.niveau.id ?? null)}
								/>
							{/if}
						{/snippet}
					</ChargementDiffere>
				{/key}
			{/if}
		</div>

		{#if controles && niveaux.length}
			<ControlesPlan {controles} onMontrer={montrer} />
		{/if}
	</EtatListe>
</section>

<style>
	.telephone {
		display: none;
	}
	@media (max-width: 767px) {
		.bureau {
			display: none;
		}
		.telephone {
			display: block;
		}
	}
	.choix,
	.gestes {
		display: flex;
		flex-flow: row wrap;
		align-items: center;
		gap: 0.6rem;
		margin-bottom: 0.8rem;
	}
	.choix select {
		width: auto;
		min-width: 14rem;
	}
</style>

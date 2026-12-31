<!--
  ConsignesArrivantAnglais.svelte — la version anglaise des consignes de la fiche
  arrivant, relue et validée par le conseil syndical (#3338).

  ## Pourquoi

  Décision de Philippe du 10/12/2026 : les consignes sont un document important, elles
  se traduisent — « pré-traduites, le CS corrige ». Le produit propose ce qu'il sait
  déjà traduire (le modèle, une version relue d'avant) ; le reste arrive vide, le
  français en regard. Aucun service de traduction : le texte ne quitte pas le serveur.

  ## Ce que l'écran dit, et ce qui est servi

  L'état est SERVI (`api/app/utils/consignes_anglais.py`), jamais recalculé ici. Une
  proposition n'est jamais servie : tant qu'elle n'est pas validée, le lecteur anglais lit
  le français. Si le français change ensuite, la version est « périmée » : l'écran le dit,
  et rien ne la retraduit sans le conseil.

  ## Le geste

  Comme le français juste au-dessus : lecture, puis le crayon ; le formulaire prend la
  place de la lecture. La case « Validée » part avec l'enregistrement : décochée, la
  version reste une proposition. Une proposition complète se valide aussi telle quelle.

  Le bandeau est rendu ICI et non par l'onglet : « À relire » ou « Périmée » doit se lire
  sans déplier, et c'est ce composant qui lit l'état (arbitrage n° 143).
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import {
		consignesArrivant as consignesApi,
		type ConsigneArrivant,
		type ConsignesAnglais,
		type EtatConsignesAnglais,
	} from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import Drapeau from '#lib/components/Drapeau.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import ChampsRubriqueConsigne from '#lib/components/ChampsRubriqueConsigne.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { LANGUES_AFFICHEES, t } from '#lib/i18n/index.ts';
	import { safeHtml } from '#lib/sanitize.ts';

	export let ouvert: boolean;
	export let surBascule: () => void;

	let lues: ConsignesAnglais | null = null;
	let chargement = true;
	let erreur = '';
	let edition = false;
	let enregistrement = false;
	let saisie: ConsigneArrivant[] = [];
	let saisieAccueil = '';
	let valider = false;

	const vide = (c: ConsigneArrivant) => !c.titre.trim() || !c.contenu.trim();

	$: incomplete = !saisieAccueil.trim() || saisie.some(vide);
	$: complete = !!lues?.accueil?.trim() && !(lues?.consignes ?? []).some(vide);
	/** Ce que dit le badge : l'état servi, ou « périmée » quand le français a changé. */
	type EtatAffiche = EtatConsignesAnglais | 'perimee';
	let etat: EtatAffiche | undefined;
	$: etat = lues?.perimee ? 'perimee' : lues?.etat;
	$: lisible = !!lues && lues.etat !== 'aucune';
	//  Le libellé et l'aide de chaque état : écrits en clair, pour le catalogue.
	let badges: Record<EtatAffiche, { teinte: string; libelle: string }>;
	$: badges = {
		modele: { teinte: 'badge-green', libelle: $t('Modèle traduit') },
		aucune: { teinte: 'badge-gray', libelle: $t('Aucune version anglaise') },
		proposee: { teinte: 'badge-orange', libelle: $t('À relire') },
		validee: { teinte: 'badge-green', libelle: $t('Validée') },
		perimee: { teinte: 'badge-red', libelle: $t('Périmée') },
	};
	let aides: Record<EtatAffiche, string>;
	$: aides = {
		modele: $t('La résidence garde le modèle : sa traduction est servie aux lecteurs anglais.'),
		aucune: $t('Les lecteurs anglais lisent les consignes en français.'),
		proposee: $t(
			'Proposition du produit, pas encore servie : les lecteurs anglais lisent le français tant que vous ne l’avez pas validée.',
		),
		validee: $t('Les lecteurs anglais lisent cette version.'),
		perimee: lues?.servie
			? $t('Le français a changé depuis la traduction : relisez-la. Elle reste servie jusque-là.')
			: $t('Le français a changé depuis la traduction : relisez-la.'),
	};

	onMount(async () => {
		try {
			lues = await consignesApi.lireAnglais();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	});

	function modifier() {
		saisie = (lues?.consignes ?? []).map((c) => ({ ...c }));
		saisieAccueil = lues?.accueil ?? '';
		//  Une version servie le reste : décocher la retirerait aux lecteurs anglais.
		valider = lues?.etat === 'validee';
		edition = true;
	}

	async function envoyer(consignes: ConsigneArrivant[], accueil: string, servir: boolean) {
		enregistrement = true;
		try {
			lues = await consignesApi.enregistrerAnglais(consignes, accueil, servir);
			edition = false;
			toast(
				'success',
				servir ? $t('Version anglaise validée') : $t('Proposition enregistrée, non servie'),
			);
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enregistrement = false;
		}
	}

	const enregistrer = () =>
		envoyer(
			saisie.map((c) => ({ titre: c.titre.trim(), contenu: c.contenu.trim() })),
			saisieAccueil.trim(),
			valider,
		);
</script>

<SectionRepliee
	titre={$t('Consignes de la fiche arrivant, en anglais')}
	niveau={2}
	precision={erreur ? $t('Chargement impossible') : ''}
	{ouvert}
	{surBascule}
	enSerie
	garder
>
	<Drapeau slot="avant" pays={LANGUES_AFFICHEES.en.drapeau} />
	<svelte:fragment slot="etat">
		{#if etat}<Badge teinte={badges[etat].teinte}>{badges[etat].libelle}</Badge>{/if}
	</svelte:fragment>
	<EtatListe {chargement} {erreur} vide={!lues}>
		{#if lues && etat}
			<p class="consignes-aide">{aides[etat]}</p>
			{#if edition}
				<form on:submit|preventDefault={enregistrer}>
					<div class="consigne-rubrique">
						<p class="consigne-texte francais" lang="fr">
							{@html safeHtml(lues.francais.rendu.accueil)}
						</p>
						<label class="field">
							<span>{$t('Phrase d’accueil')}<EtoileRequis vide={!saisieAccueil.trim()} /></span>
							<textarea rows="3" maxlength="1000" lang="en" bind:value={saisieAccueil}></textarea>
						</label>
					</div>
					{#each saisie as _rubrique, i (i)}
						<div class="consigne-rubrique">
							<p class="consigne-texte francais" lang="fr">
								<strong>{lues.francais.consignes[i]?.titre}</strong><span>
									{@html safeHtml(lues.francais.rendu.consignes[i])}
								</span>
							</p>
							<ChampsRubriqueConsigne bind:rubrique={saisie[i]} lang="en" />
						</div>
					{/each}
					<label class="checkbox-field">
						<input type="checkbox" bind:checked={valider} />
						{$t('Validée : la servir aux lecteurs anglais')}
					</label>
					<p class="consignes-aide">
						<PhraseBalisee
							phrase={$t(
								'Le français est rappelé au-dessus de chaque champ. Mêmes conventions : une ligne par consigne, {gras} en gras, {syndic} et {site} remplis à l’impression.',
							)}
							code={{ gras: $t('**texte**'), syndic: '{syndic}', site: '{site}' }}
						/>
					</p>
					<PiedFormulaire
						enCours={enregistrement}
						desactive={incomplete}
						on:annule={() => (edition = false)}
					/>
				</form>
			{:else}
				<div>
					{#if lisible}
						<div class="consigne-rubrique" lang="en">
							<strong>{$t('Phrase d’accueil')}</strong>
							<!--  Le rendu SERVI, gras compris : la règle de la fiche (#3357). -->
							<p class="consigne-texte" class:a-traduire={!lues.accueil}>
								{#if lues.accueil}{@html safeHtml(lues.rendu.accueil)}{:else}{$t('À traduire')}{/if}
							</p>
						</div>
						{#each lues.consignes as rubrique, i (i)}
							<div class="consigne-rubrique" lang="en">
								<strong class:a-traduire={!rubrique.titre}>
									{rubrique.titre || $t('À traduire')}
								</strong>
								<p class="consigne-texte" class:a-traduire={!rubrique.contenu}>
									{#if rubrique.contenu}{@html safeHtml(lues.rendu.consignes[i])}{:else}{$t(
											'À traduire',
										)}{/if}
								</p>
							</div>
						{/each}
					{/if}
					<div class="gestes">
						{#if lues.etat === 'proposee' && !lues.perimee && complete}
							<button
								type="button"
								class="btn btn-sm btn-primary"
								disabled={enregistrement}
								on:click={() => lues && envoyer(lues.consignes, lues.accueil, true)}
							>
								{$t('Valider et servir')}
							</button>
						{/if}
						<button
							type="button"
							class="btn-icon btn-icon-edit"
							aria-label={$t('Relire la version anglaise')}
							title={$t('Relire la version anglaise')}
							on:click={modifier}
						>
							<Icon name="pencil" size={13} />
						</button>
					</div>
				</div>
			{/if}
		{/if}
	</EtatListe>
</SectionRepliee>

<style>
	/*  Les rubriques se lisent comme celles du français (`styles/consignes.css`).
	    Le français en regard : lu, pas saisi — plus discret que le champ. */
	.francais {
		margin: 0 0 0.5rem;
		padding-left: 0.6rem;
		border-left: 3px solid var(--color-border);
		color: var(--color-text-muted);
		font-size: var(--fs-sm);
	}
	.francais strong {
		display: block;
	}
	/*  Ce que le produit n'a pas su proposer : dit, et discret. */
	.a-traduire {
		color: var(--color-text-muted);
		font-style: italic;
		font-weight: normal;
	}
	.gestes {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}
</style>

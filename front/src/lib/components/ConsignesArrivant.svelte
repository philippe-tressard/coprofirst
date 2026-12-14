<!--
  ConsignesArrivant.svelte — les consignes imprimées sur la fiche arrivant,
  éditables par le conseil syndical (#1727).

  ## Pourquoi

  Elles étaient écrites en dur dans `api/app/utils/fiche_arrivant.py` : jours de
  collecte des encombrants par rue, nom du syndic. Changer un jour de collecte
  demandait une livraison, et une autre copropriété aurait imprimé les nôtres.

  ## Du texte, jamais du HTML

  La fiche est une page servie à tout utilisateur connecté, et le serveur échappe
  ce qu'on écrit ici. Trois conventions seulement, rappelées sous le formulaire :
  `**gras**`, `{syndic}` pour le nom du syndic — lu dans le contrat au moment
  d'imprimer, jamais recopié : il périmerait au premier changement de syndic —,
  et `{site}` pour l'adresse du site.

  ## La phrase d'accueil

  Le paragraphe sous « Bonjour et bienvenue ! » était écrit en dur dans la fiche :
  le conseil ne pouvait pas le corriger (09/11/2026). Il se saisit en tête du
  même formulaire, et part avec les rubriques.

  ## Le geste

  Lecture, puis le crayon : le formulaire prend la place de la lecture, comme
  l'en-tête du syndic juste en dessous (`EnteteSyndic`). Une rubrique se retire
  tant qu'il en reste une ; le serveur en borne le nombre et la longueur.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import {
		consignesArrivant as consignesApi,
		type ConsigneArrivant,
		type ConsignesArrivant,
	} from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { safeHtml } from '#lib/sanitize.ts';

	/** Le serveur en refuse davantage (`utils/consignes_arrivant.Consignes`). */
	const MAX_RUBRIQUES = 12;

	let lues: ConsignesArrivant | null = null;
	let chargement = true;
	let erreur = '';
	let edition = false;
	let enregistrement = false;
	let saisie: ConsigneArrivant[] = [];
	let saisieAccueil = '';

	$: incomplete = !saisieAccueil.trim() || saisie.some((c) => !c.titre.trim() || !c.contenu.trim());

	onMount(async () => {
		try {
			lues = await consignesApi.lire();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	});

	function modifier() {
		saisie = (lues?.consignes ?? []).map((c) => ({ ...c }));
		saisieAccueil = lues?.accueil ?? '';
		edition = true;
	}

	async function enregistrer() {
		enregistrement = true;
		try {
			lues = await consignesApi.enregistrer(
				saisie.map((c) => ({ titre: c.titre.trim(), contenu: c.contenu.trim() })),
				saisieAccueil.trim(),
			);
			edition = false;
			toast('success', $t('Consignes enregistrées'));
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enregistrement = false;
		}
	}
</script>

<EtatListe {chargement} {erreur} vide={!lues?.consignes.length}>
	{#if edition}
		<form on:submit|preventDefault={enregistrer}>
			<div class="consigne-rubrique">
				<label class="field">
					<span>{$t('Phrase d’accueil')}<EtoileRequis vide={!saisieAccueil.trim()} /></span>
					<textarea rows="3" maxlength="1000" bind:value={saisieAccueil}></textarea>
				</label>
			</div>
			{#each saisie as _rubrique, i (_rubrique)}
				<div class="consigne-rubrique">
					<label class="field">
						<span>{$t('Titre|rubrique')}<EtoileRequis vide={!saisie[i].titre.trim()} /></span>
						<input type="text" maxlength="120" bind:value={saisie[i].titre} />
					</label>
					<label class="field">
						<span>{$t('Texte')}<EtoileRequis vide={!saisie[i].contenu.trim()} /></span>
						<textarea rows="5" maxlength="4000" bind:value={saisie[i].contenu}></textarea>
					</label>
					{#if saisie.length > 1}
						<button
							type="button"
							class="btn btn-sm btn-outline btn-retirer"
							aria-label={$t('Retirer cette rubrique')}
							on:click={() => (saisie = saisie.filter((_, j) => j !== i))}
						>
							{$t('− Retirer')}
						</button>
					{/if}
				</div>
			{/each}
			{#if saisie.length < MAX_RUBRIQUES}
				<button
					type="button"
					class="btn btn-sm btn-outline"
					on:click={() => (saisie = [...saisie, { titre: '', contenu: '' }])}
				>
					{$t('+ Nouvelle rubrique')}
				</button>
			{/if}
			<p class="consignes-aide">
				<PhraseBalisee
					phrase={$t(
						'Une ligne par consigne. {gras} s’imprime en gras ; {syndic} est remplacé par le nom du syndic du contrat en cours, {site} par l’adresse du site.',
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
	{:else if lues}
		<!--  Le FRANÇAIS, tel que la fiche l'imprime, quelle que soit la langue de l'écran :
		      sa version anglaise se relit juste en dessous (`ConsignesArrivantAnglais`,
		      #3338). L'habillage se traduit. -->
		<div>
			{#if !lues.personnalisees}
				<p class="consignes-aide">
					{$t('Modèle générique : la résidence n’a pas encore écrit les siennes.')}
				</p>
			{/if}
			<div class="consigne-rubrique">
				<strong>{$t('Phrase d’accueil')}</strong>
				<!--  Le rendu SERVI, gras compris : la règle de la fiche (#3357). -->
				<p class="consigne-texte" lang="fr">{@html safeHtml(lues.rendu.accueil)}</p>
			</div>
			{#each lues.consignes as rubrique, i (rubrique)}
				<div class="consigne-rubrique">
					<strong lang="fr">{rubrique.titre}</strong>
					<p class="consigne-texte" lang="fr">{@html safeHtml(lues.rendu.consignes[i])}</p>
				</div>
			{/each}
			<button
				type="button"
				class="btn-icon btn-icon-edit"
				aria-label={$t('Modifier les consignes')}
				title={$t('Modifier les consignes')}
				on:click={modifier}
			>
				<Icon name="pencil" size={13} />
			</button>
		</div>
	{/if}
</EtatListe>

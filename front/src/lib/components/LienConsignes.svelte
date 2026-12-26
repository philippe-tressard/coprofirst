<!--
  **Le lien vers les consignes de la copropriété** — la fiche que reçoit un
  arrivant (règlement intérieur, tri, accès, stationnement, contacts).

  ## Pourquoi ce composant (#779, 01/10/2026)

  Il était écrit trois fois : l'accueil, l'annuaire et l'onglet Annuaire de
  l'Espace CS. Les copies avaient divergé — « Consignes **de la** copropriété »
  📋 sur l'accueil, « Consignes **de** copropriété » 📄 ailleurs, avec leurs
  styles en ligne. Le libellé retenu est celui du manuel et du courriel
  d'arrivée : c'est le nom sous lequel l'arrivant reçoit la fiche.

  ## Deux formes, une notion

  | `forme` | Où | Pourquoi |
  |---|---|---|
  | `pastille` | au bout de la rangée de raccourcis de l'accueil | se lit une fois, sert tout le temps : un lien stable, pas un bandeau |
  | `bouton` | au pied d'un annuaire | un renvoi parmi d'autres contacts |

  🔴 La `carte` pleine largeur en tête de l'accueil est devenue une `pastille`
  le 31/10/2026 (#2397, maquette A2 arbitrée à l'écran) : elle prenait la
  hauteur d'un bandeau pour un lien qu'on ouvre rarement. Son sous-titre — ce que
  la fiche contient — passe dans le nom accessible et la bulle de survol.

  `misEnAvant` habille la pastille en avertissement — l'appelant la pose pour un
  locataire, qui n'a pas d'autre accès aux règles de l'immeuble.

  ## La langue de la fiche (#3338)

  La fiche s'ouvre dans la langue de l'écran. `choixLangue` (bouton seulement) offre les
  deux, au choix de qui imprime : l'Espace CS, qui remet la fiche à un arrivant dont la
  langue n'est pas la sienne. Les langues se disent dans leur propre langue, comme au
  Profil (`ChoixLangue`), chacune derrière son drapeau, décoratif (#3359).

  🔒 `npm run lint:lien-consignes` refuse l'adresse de la fiche écrite ailleurs.
-->
<script lang="ts">
	import Drapeau from '#lib/components/Drapeau.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import { admin as adminApi } from '#lib/api/index.ts';
	import { LANGUES, LANGUES_AFFICHEES, langue, t } from '#lib/i18n/index.ts';
	import { ouverturePdf } from '#lib/ouverture-pdf.ts';

	export let forme: 'pastille' | 'bouton' = 'bouton';
	/** Pastille seulement : habillée en avertissement. */
	export let misEnAvant = false;
	/** Bouton seulement : une fiche par langue, au choix de qui imprime (#3338). */
	export let choixLangue = false;

	//  La fiche se compose à la demande : le sablier clignote, puis elle s'ouvre (#4099).
	const pdf = ouverturePdf();

	//  L'adresse vient du client d'API : elle s'écrivait ici en dur (#1578). La fiche
	//  suit la langue de l'écran.
	$: adresse = adminApi.ficheArrivantUrl($langue);
	//  Une fiche par langue, son drapeau devant son nom (#3359) : `LANGUES_AFFICHEES`.
	const IMPRESSIONS = LANGUES.map((l) => ({ langue: l, ...LANGUES_AFFICHEES[l] }));
	$: libelle = $t('Consignes de la copropriété');
	$: contenu = $t('Règlement intérieur, tri sélectif, accès, stationnement et contacts utiles');
</script>

{#if forme === 'pastille'}
	<a
		href={adresse}
		target="_blank"
		rel="noopener"
		class="consignes-pastille"
		class:mis-en-avant={misEnAvant}
		aria-busy={$pdf.has(adresse)}
		on:click={(e) => pdf.suivre(e, adresse)}
		aria-label={$t('{libelle} — {contenu} (nouvel onglet)', { libelle, contenu })}
		title={contenu}
	>
		<IconeAttente enCours={$pdf.has(adresse)}><Icon name="file-text" size={14} /></IconeAttente>
		{$t('Consignes')}
	</a>
{:else if choixLangue}
	<div class="form-actions consignes-langues">
		<span class="consignes-langues-libelle">📄 {libelle}</span>
		{#each IMPRESSIONS as fiche (fiche.langue)}
			{@const adresseFiche = adminApi.ficheArrivantUrl(fiche.langue)}
			<a
				href={adresseFiche}
				target="_blank"
				rel="noopener"
				hreflang={fiche.langue}
				lang={fiche.langue}
				class="btn btn-outline consignes-bouton"
				aria-busy={$pdf.has(adresseFiche)}
				on:click={(e) => pdf.suivre(e, adresseFiche)}
				aria-label={$t('{libelle} — {contenu} (nouvel onglet)', { libelle, contenu: fiche.nom })}
			>
				<IconeAttente enCours={$pdf.has(adresseFiche)}>
					<Drapeau pays={fiche.drapeau} />
				</IconeAttente>
				{fiche.nom}
			</a>
		{/each}
	</div>
{:else}
	<div class="form-actions">
		<a
			href={adresse}
			target="_blank"
			rel="noopener"
			class="btn btn-outline consignes-bouton"
			aria-busy={$pdf.has(adresse)}
			on:click={(e) => pdf.suivre(e, adresse)}
		>
			<IconeAttente enCours={$pdf.has(adresse)}><span aria-hidden="true">📄</span></IconeAttente>
			{libelle}
		</a>
	</div>
{/if}

<style>
	/* ═══ Pastille ═══════════════════════════════════════════════════════
	   La forme d'une pastille de raccourci, en plus discret : sans fond tant
	   qu'elle n'est pas mise en avant — un renvoi, pas un lieu de travail. Sa
	   place (au bout de la rangée) est décidée par la rangée, pas ici. */
	.consignes-pastille {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		padding: 0.4rem 0.8rem;
		border-radius: 2rem;
		border: 1px dashed var(--color-border-champ);
		font-size: var(--fs-sm);
		font-weight: 500;
		color: var(--color-text-muted);
		text-decoration: none;
		white-space: nowrap;
		transition:
			border-color var(--duree-geste),
			color var(--duree-geste),
			transform var(--duree-geste) var(--ease-out);
	}
	@media (hover: hover) and (pointer: fine) {
		.consignes-pastille:hover {
			border-color: var(--color-primary);
			color: var(--color-primary);
		}
	}
	.consignes-pastille:active {
		transform: scale(0.97);
	}
	.consignes-pastille:focus-visible {
		outline: 2px solid var(--color-accent);
		outline-offset: 2px;
	}
	.consignes-pastille.mis-en-avant {
		border-style: solid;
		border-color: var(--color-warning);
		background: var(--color-warning-fond);
		color: var(--color-warning-texte);
	}
	@media (max-width: 767px) {
		.consignes-pastille {
			font-size: var(--fs-2xs);
			padding: 0.35rem 0.65rem;
		}
	}

	/* ═══ Bouton ══════════════════════════════════════════════════════════
	   Rangé à droite par `.form-actions` (normes.css), qui lui donne aussi sa
	   cible de 44 px au doigt et toute la largeur sur un petit téléphone. */
	.consignes-bouton {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-size: var(--fs-md);
	}
	/*  Une fiche par langue : le libellé dit ce qu'on imprime, les boutons en quelle langue. */
	.consignes-langues {
		align-items: center;
		flex-wrap: wrap;
	}
	.consignes-langues-libelle {
		color: var(--color-text-muted);
		font-size: var(--fs-sm);
	}
</style>

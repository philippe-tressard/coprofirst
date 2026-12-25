<!--
  Une section du Profil qui tient la liste de ce qui ouvre le compte ailleurs que par
  cette session — les TV appairées, les passkeys (#3775) : son titre, ce qu'elle est, le
  geste d'ajout et sa boîte de création en place, puis chaque ligne avec son nom, son
  dernier usage, sa date d'ajout et son bouton « Retirer ».

  Les deux sections la rendaient chacune de son côté, au balisage près. Ce composant ne
  porte que le RENDU : charger, ajouter, confirmer puis retirer restent à la section, qui
  sait ce que le retrait emporte et le dit dans sa confirmation. Les champs de l'ajout
  arrivent par le slot ; ce qui se dit quand l'ajout n'est pas offert, par `sans-ajout` ;
  une aide repliée sous l'introduction, par `mode-d-emploi` (#4059).

  Les gestes arrivent en PROPS (`onAjouter`, `onFermer`, `onRetirer`), jamais en `on:` :
  Svelte 5 ne relaie pas un événement de composant à travers celui-ci.
-->
<script lang="ts" generics="T extends { id: number; nom: string }">
	import BoutonNouveau from '#lib/components/BoutonNouveau.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let titre: string;
	/** Ce que la liste est, et ce qu'elle engage — sous le titre. */
	export let intro: string;
	/** Le bouton d'ajout, et le titre de sa boîte de création. */
	export let libelleAjout: string;
	/** `false` : l'ajout ne s'offre pas ici (le slot `sans-ajout` dit pourquoi). */
	export let ajoutOffert = true;
	export let ouvert = false;
	export let enCours: boolean;
	export let complet: boolean;
	export let onAjouter: () => void;
	export let onFermer: () => void;

	export let liste: T[];
	export let chargement: boolean;
	export let erreur: string;
	export let messageVide: string;
	/** Ce qui précède le nom — un pictogramme, avec son espace. */
	export let prefixe = '';
	/** « Dernière connexion : … », ou la phrase de ce qui n'a pas encore servi. */
	export let usage: (element: T) => string;
	/** « ajoutée le … ». */
	export let ajout: (element: T) => string;
	/** Le nom accessible du bouton : il nomme la ligne, « Retirer » seul ne dit pas laquelle. */
	export let libelleRetirer: (element: T) => string;
	export let onRetirer: (element: T) => void;
</script>

<section class="card section-liste">
	<h2 class="section-title">{titre}</h2>
	<p class="aide">{intro}</p>
	<slot name="mode-d-emploi" />
	{#if ajoutOffert}
		<div class="actions-onglet">
			<BoutonNouveau {ouvert} libelle={libelleAjout} on:basculer={() => (ouvert = true)} />
		</div>
	{:else}
		<slot name="sans-ajout" />
	{/if}

	{#if ouvert}
		<FormulaireCreation titre={libelleAjout}>
			<form on:submit|preventDefault={onAjouter}>
				<slot />
				<PiedFormulaire {enCours} desactive={!complet} on:annule={onFermer} />
			</form>
		</FormulaireCreation>
	{/if}

	<EtatListe {chargement} {erreur} vide={liste.length === 0} {messageVide} compact>
		<ul class="liste-lignes">
			{#each liste as element (element.id)}
				<li>
					<span class="nom">{prefixe}{element.nom}</span>
					<small class="aide">{usage(element)}{SEPARATEUR.point}{ajout(element)}</small>
					<button
						type="button"
						class="btn btn-sm btn-danger"
						aria-label={libelleRetirer(element)}
						on:click={() => onRetirer(element)}
					>
						{$t('Retirer')}
					</button>
				</li>
			{/each}
		</ul>
	</EtatListe>
</section>

<style>
	/*  `.section-title`, `.aide`, `.btn`, `.actions-onglet` : la charte (composants.css) ;
	    la liste : `.liste-lignes` (styles/lignes.css). */
	.section-liste {
		margin-bottom: 1.5rem;
	}
</style>

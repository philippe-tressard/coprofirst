<!--
  ReglagesListe.svelte — la grille des RÉGLAGES d'une liste à gouttière : la
  recherche en tête, les rangées de filtres dessous, chaque libellé dans une
  colonne de la largeur de la gouttière des cartes.

  ## Pourquoi (10/10/2026, maquette B « Gouttière »)

  Sur la page Affaires, les libellés des filtres tiennent dans une colonne de la
  largeur de la gouttière, et les champs commencent là où commence le contenu
  d'une carte : une seule grille du haut au bas de la page. Cette grille vivait
  dans `FiltresAffaires` ; la page Affaires étant devenue le standard du site le
  soir même, elle en sort — une deuxième page qui la recopierait ferait la
  deuxième écriture du même objet (`standards/02`).

  Ce composant ne filtre rien et ne connaît aucun objet : il pose la grille, et
  l'appelant y range `ChampRecherche`, `ChoixPastilles libelleDevant`,
  `FiltrePerimetre libelleDevant`… Leur balisage et leur accessibilité ne
  changent pas — ils s'y fondent (`display: contents`).

  `uneLigne` (#4429) : la rangée et la recherche côte à côte, quand la liste n'a
  qu'une rangée. Ne s'emploie pas directement : `ReglagesUneLigne` porte aussi la
  loupe du téléphone, sans laquelle le champ n'y serait pas atteignable.

  🔢 Le compteur est celui de chaque rangée (`compte`, ux-patterns §5) : la
  grille ne le porte pas.
-->
<script lang="ts">
	/** La rangée et la recherche sur une seule ligne — par `ReglagesUneLigne`. */
	export let uneLigne = false;
	/** Au téléphone, le champ a pris la place des pastilles. */
	export let rechercheOuverte = false;
</script>

<div
	class="filtres-gouttiere"
	class:une-ligne={uneLigne}
	class:recherche-ouverte={rechercheOuverte}
>
	<slot />
</div>

<style>
	/*  La colonne des libellés : la gouttière ET le liseré gauche de la carte
	    (4 px, `.carte-liste`), pour que les champs partent du même bord que le
	    contenu des cartes. Au-dessous de 768 px, une colonne : libellé au-dessus. */
	.filtres-gouttiere {
		display: grid;
		grid-template-columns: calc(var(--largeur-gouttiere) + 4px) minmax(0, 1fr);
		align-items: center;
		gap: 0.6rem 0;
		margin-bottom: 1.25rem;
		/*  L'aide au focus de `ChampRecherche` se place sur cette grille. */
		position: relative;
	}
	.filtres-gouttiere > :global(.champ-recherche),
	.filtres-gouttiere > :global(.choix-libelle-devant) {
		display: contents;
	}
	/*  Plus petits que les libellés de formulaire, et c'est voulu : ils tiennent
	    dans la gouttière (« RECHERCHE » est le plus long), et ils nomment des
	    réglages, pas des champs à remplir. `e2e/gouttiere-nature` mesure qu'ils
	    y tiennent. */
	.filtres-gouttiere :global(.libelle-devant) {
		margin: 0;
		padding-right: 0.5rem;
		font-size: var(--fs-2xs);
		font-weight: 600;
		letter-spacing: 0.06em;
		color: var(--color-text-muted);
	}
	.filtres-gouttiere :global(.recherche-saisie) {
		max-width: 52rem;
	}
	.filtres-gouttiere :global(.aide) {
		grid-column: 2;
		margin: -0.3rem 0 0.2rem;
	}
	/*  Une ligne : gouttière, pastilles, puis les deux tiers de ce qui reste, calés
	    sur le bord droit des cartes. Le plancher garde un champ utilisable quand
	    les pastilles prennent la place. */
	@media (min-width: 768px) {
		.filtres-gouttiere.une-ligne {
			grid-template-columns: calc(var(--largeur-gouttiere) + 4px) auto minmax(11rem, 1fr);
		}
		.une-ligne :global(.recherche-saisie) {
			justify-self: end;
			width: max(66%, min(100%, 18rem));
			padding-left: 1rem;
		}
		.une-ligne :global(.recherche-cadre) {
			min-width: 0;
		}
		/*  Toute la largeur : tenue à la colonne du champ, elle passerait sous la
		    première carte vers 768 px. */
		.une-ligne :global(.aide) {
			grid-column: 1 / -1;
			justify-self: end;
			text-align: right;
		}
		.filtres-gouttiere :global(.aide-au-focus .aide) {
			margin: 0.15rem 0 0;
		}
	}
	@media (max-width: 767px) {
		.filtres-gouttiere {
			grid-template-columns: minmax(0, 1fr);
			gap: 0.3rem 0;
		}
		/*  La rangée et la loupe ; ouverte, le champ et sa fermeture. ✕ vide le champ
		    et ramène les pastilles : celui de la saisie ferait double emploi. */
		.filtres-gouttiere.une-ligne {
			grid-template-columns: minmax(0, 1fr) auto;
			column-gap: 0.5rem;
		}
		.une-ligne :global(.libelle-devant),
		.une-ligne :global(.aide) {
			grid-column: 1 / -1;
		}
		.une-ligne :global(.aide) {
			order: 1;
			margin: 0;
		}
		.une-ligne :global(.effacer),
		.une-ligne.recherche-ouverte > :global(.choix-libelle-devant),
		.une-ligne:not(.recherche-ouverte) > :global(.champ-recherche) {
			display: none;
		}
		.filtres-gouttiere :global(.aide) {
			grid-column: 1;
		}
		.filtres-gouttiere :global(.libelle-devant) {
			margin-top: 0.5rem;
		}
	}
</style>

<!--
  Gouttiere.svelte — la colonne de gauche d'une carte de liste : QUAND, puis
  CE QUI LA CLASSE.

  ## Pourquoi (10/10/2026, maquette B « Gouttière », choisie parmi cinq)

  Demandé pour les affaires : une liste « plus premium et aérée, sans perdre
  aucune information ». La liste se parcourt par le temps : la date, rangée en
  bout de dernière ligne, obligeait l'œil à zigzaguer d'une carte à l'autre.
  Elle monte en tête d'une colonne ; ce qui classe l'objet se lit dessous. Tout
  ce qui SITUE un objet est à gauche, tout ce qui se LIT est à droite.

  🔴 Le soir même, la page Affaires est devenue le STANDARD du site (« applique-le
  à toutes les pages ») : ce composant s'appelait `GouttiereAffaire` et ne savait
  lire qu'une affaire. Il prend désormais une date et un classement — la NATURE
  d'une affaire (`gouttiereAffaire`, `#lib/tickets`), le type d'un prestataire,
  la rubrique d'une question… Ce que l'objet n'a pas ne s'invente pas : sans
  date, la colonne ne porte que le classement.

  🔒 Il n'est rendu QUE par `CarteListe` (`lint:carte-liste`), qui pose la
  colonne dès qu'il y a de quoi la remplir : une carte ne l'appelle plus
  elle-même, et ne peut donc plus oublier `.a-gouttiere` ni le rendre ailleurs
  qu'en premier enfant.

  La TEINTE du classement est portée par la carte (`--nature-fort`, posé par
  `[data-nature]` dans `styles/normes.css`) : ce composant la lit, il ne la
  décide pas. Sans teinte, le classement prend le Bleu Seine de la charte.

  🔴 Une carte qui a une gouttière NE PASSE PLUS sa date à `EnteteCarte` : deux
  dates sur une carte en feraient deux faits. `CarteListe` pose la classe
  `a-gouttiere`, qui lui réserve la colonne (`normes.css`).

  La date et l'heure ne sont plus en grand depuis le 25/12/2026 : « l'horaire n'a
  pas d'importance particulière », et la date de même. Le jour en grand prenait la
  hauteur que demande le pied « qui a la main » (`MainGouttiere`). Le même jour, la
  date passe sur UNE ligne, l'année sur deux chiffres (« 25 déc. 26 ») ; la date
  entière se lit au survol.

  Au téléphone (≤ 480 px) la colonne prendrait la place du titre : elle devient
  une LIGNE d'en-tête — « 5 oct. 26 · CAL. » —, posée au-dessus du titre.
-->
<script lang="ts">
	import Icon from '#lib/components/Icon.svelte';
	import { fmtDate, fmtDateCompacte, fmtTime } from '#lib/date.ts';
	import type { ClasseGouttiere } from '#lib/gouttiere.ts';

	/** L'instant qui situe l'objet (ISO), ou rien. */
	export let quand: string | null | undefined = null;
	/** Ce qui classe l'objet — nature, type, rubrique —, ou rien. */
	export let classe: ClasseGouttiere | null = null;
	/**  L'HEURE de l'instant, et non son jour : quand le jour est déjà dit par
	 *   l'intitulé du groupe (le fil d'activité, groupé sous « Aujourd'hui »,
	 *   « Hier »…), le répéter sur chaque carte ne dirait rien (10/10/2026). */
	export let heure = false;
</script>

<div class="gouttiere">
	{#if quand && heure}
		<time class="g-date" datetime={quand}>{fmtTime(quand)}</time>
	{:else if quand}
		<time class="g-date" datetime={quand} title={fmtDate(quand)}>{fmtDateCompacte(quand)}</time>
	{/if}
	{#if classe}
		<span class="g-nature" title={classe.libelle}>
			<Icon name={classe.icone} size={18} />
			<abbr title={classe.libelle}>{classe.abrege}</abbr>
		</span>
	{/if}
	<!--  Ce qui tient lieu de classement quand l'objet en a un autre — le vote
	      d'une idée, par exemple. Posé sous le reste, dans la même colonne. -->
	<slot />
</div>

<style>
	/*  La PREMIÈRE COLONNE de la grille que la carte pose (`.a-gouttiere`,
	    `normes.css`) : elle traverse toutes les rangées, s'étire sur une carte
	    haute et fait grandir une carte courte — posée en absolu, elle débordait
	    sous elle (#1819). Son fond est un pierre ADOUCI — la charte, mêlée au
	    blanc de la carte : le repère existe sans crier. */
	.gouttiere {
		--g-retrait-x: 0.25rem;
		--g-retrait-y: 0.85rem;
		grid-column: 1;
		grid-row: 1 / -1;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.75rem;
		padding: var(--g-retrait-y) var(--g-retrait-x);
		background: color-mix(in srgb, var(--color-bg) 45%, var(--color-surface));
		border-right: 1px solid color-mix(in srgb, var(--color-border) 60%, transparent);
		border-radius: var(--radius) 0 0 var(--radius);
		text-align: center;
	}
	/*  Une seule ligne, l'année sur deux chiffres. Le cran `--fs-sm` et non celui du
	    texte : « 28 sept. 26 » y prend 69 px sur les 71 de la colonne, 76 au cran du
	    texte. `e2e/gouttiere-nature` mesure les douze mois. */
	.g-date {
		font-size: var(--fs-sm);
		line-height: 1.25;
		color: var(--color-text-muted);
		font-variant-numeric: lining-nums tabular-nums;
		white-space: nowrap;
	}
	/*  Le classement prend la teinte de la carte. Petites capitales espacées,
	    abrégées : écrit en entier, « CALENDRIER » élargissait la colonne
	    (#1220). `e2e/gouttiere-nature` mesure que le mot y tient. */
	.g-nature {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.2rem;
		color: var(--nature-fort, var(--color-primary));
	}
	.g-nature abbr {
		text-decoration: none;
		font-size: var(--fs-2xs);
		font-weight: 700;
		letter-spacing: 0.06em;
	}

	/*  Au pouce, une LIGNE au-dessus du titre : la date à gauche, le classement
	    au bout. Ce qui n'y tient pas (une échéance, puis qui a la main) passe à la
	    ligne plutôt que de sortir de la carte. */
	@media (max-width: 480px) {
		.gouttiere {
			grid-row: auto;
			flex-direction: row;
			align-items: center;
			flex-wrap: wrap;
			justify-content: space-between;
			row-gap: 0.3rem;
			padding: 0.4rem 0.7rem;
			border-right: 0;
			border-bottom: 1px solid color-mix(in srgb, var(--color-border) 60%, transparent);
			border-radius: var(--radius) var(--radius) 0 0;
		}
		.g-date {
			font-weight: 600;
			color: var(--color-text);
		}
		.g-nature {
			flex-direction: row;
			gap: 0.35rem;
			margin-left: auto;
		}
	}
</style>

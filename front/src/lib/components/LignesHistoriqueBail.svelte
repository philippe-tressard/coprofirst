<!--
  **Les gestes faits sur un bail** — quoi, par qui, quand (#3974). Les phrases arrivent
  composées par l'API (`utils/historique_bail_phrases`), dans la langue de qui lit : le
  site et les apps disent le même geste du même mot. Rendues sous le bail et sous chaque
  bail supprimé.
-->
<script lang="ts">
	import type { GesteBail } from '#lib/api/index.ts';
	import { fmtDatetime } from '#lib/date.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let lignes: GesteBail[];
</script>

<ul class="liste-bordee">
	{#each lignes as l, i (i)}
		<li class="ligne-geste">
			<div>{l.texte}</div>
			{#if l.commentaire}<p class="commentaire">{l.commentaire}</p>{/if}
			{#each l.precisions as precision (precision)}
				<div class="text-muted-sm">{precision}</div>
			{/each}
			<div class="text-muted-sm">
				{#if l.auteur}{$t('par {auteur}', { auteur: l.auteur })}{SEPARATEUR.point}{/if}{fmtDatetime(
					l.le,
				)}
			</div>
		</li>
	{/each}
</ul>

<style>
	.ligne-geste {
		padding: 0.4rem 0.6rem;
		font-size: var(--fs-md);
		overflow-wrap: anywhere;
	}
	/*  Les mots de quelqu'un, pas ceux du site : un filet les met à part. */
	.commentaire {
		margin: 0.3rem 0;
		padding-left: 0.6rem;
		border-left: 3px solid var(--color-border);
		white-space: pre-line;
	}
</style>

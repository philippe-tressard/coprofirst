<!--
  Les résultats d'un sondage — une barre par réponse, et les réponses libres.

  Extrait de `routes/(app)/sondages/[id]/+page.svelte` le 28/09/2026 (#1329) :
  la page faisait 510 lignes et portait dix-sept attributs `style`. Le bloc
  part avec ses règles, à l'identique.

  La PART de chaque option (en %) est SERVIE par l'API (`part`, #3060) : elle se
  calculait ici (`Math.round`), et chaque app l'aurait recalculée avec son propre
  arrondi. L'écran la lit, il ne la recompose pas.

  Masqués jusqu'à la clôture, les résultats ne sont pas des barres vides : l'API
  n'envoie pas les décomptes, et un « 0 vote » se lirait « personne n'a voté ».

  `provisoires` (16/11/2026, demandé à l'écran) : tant que le sondage est ouvert,
  les barres le disent — elles se montrent désormais AVANT le vote, au-dessus du
  formulaire, et un décompte en cours ne doit pas se lire comme un résultat.

  Une grille, pas une rangée flex par ligne (#3902, 22/12/2026, constaté à l'écran) :
  un libellé plus long que la colonne (« Favorable sous conditions ✏️ ») poussait sa
  barre, qui partait plus à droite que les autres. Les lignes partagent désormais les
  colonnes de la grille (`subgrid`) : la colonne des libellés prend la largeur du plus
  long, bornée à la moitié du bloc, et toutes les barres partent du même bord.
-->
<script lang="ts">
	import { fmtNombre, fmtPourcent } from '#lib/utils.ts';
	import { t } from '#lib/i18n/index.ts';
	export let options: {
		id: number;
		libelle: string;
		champ_libre?: boolean;
		nb_votes?: number;
		part?: number;
		reponses_libres?: string[];
	}[] = [];
	export let monVote: number | null = null;
	export let visibles = false;
	/** Le sondage est encore ouvert : le décompte peut bouger. */
	export let provisoires = false;
</script>

{#if !visibles}
	<p class="resultats-masques">
		{$t("Les résultats de ce sondage ne seront visibles qu'après sa clôture.")}
	</p>
{:else}
	{#if provisoires}
		<p class="resultats-provisoires">
			{$t('Résultats provisoires : le sondage est encore ouvert.')}
		</p>
	{/if}
	<div class="resultats-grille">
		{#each options as opt (opt.id)}
			<div class="result-row" class:winner={opt.id === monVote}>
				<div class="result-label">
					{opt.libelle}
					{#if opt.champ_libre}<span class="champ-libre-badge" title={$t('Champ de précision')}>
							✏️
						</span>{/if}
					{#if opt.id === monVote}<span class="badge badge-blue mon-vote">
							{$t('Mon vote ✓')}
						</span>{/if}
				</div>
				<div class="result-bar-wrap">
					<div class="result-bar" style="width:{opt.part ?? 0}%"></div>
				</div>
				<div class="result-pct">{fmtPourcent(opt.part)}</div>
				<div class="result-votes">{fmtNombre(opt.nb_votes)}</div>
			</div>
			{#if opt.champ_libre && opt.reponses_libres?.length}
				<div class="reponses-libres-list">
					{#each opt.reponses_libres as rep, ri (`${ri}|${rep}`)}
						<blockquote class="reponse-libre-item">«&#160;{rep}&#160;»</blockquote>
					{/each}
				</div>
			{/if}
		{/each}
	</div>
{/if}

<style>
	.resultats-grille {
		display: grid;
		grid-template-columns: fit-content(50%) minmax(3rem, 1fr) auto auto;
		column-gap: 0.75rem;
		row-gap: 0.6rem;
		align-items: center;
	}
	.result-row {
		display: grid;
		grid-template-columns: subgrid;
		grid-column: 1 / -1;
		align-items: center;
	}
	.result-label {
		font-size: var(--fs-base);
	}
	.mon-vote {
		margin-left: 0.5rem;
	}
	.result-bar-wrap {
		height: 0.7rem;
		background: var(--color-bg);
		border-radius: 99px;
		overflow: hidden;
		border: 1px solid var(--color-border);
	}
	.result-bar {
		height: 100%;
		background: var(--color-primary);
		border-radius: 99px;
		transition: width var(--duree-apparition) var(--ease-out);
	}
	.result-pct {
		min-width: 3rem;
		text-align: right;
		font-size: var(--fs-md);
		font-weight: 600;
	}
	.result-votes {
		min-width: 3rem;
		text-align: right;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.resultats-masques {
		font-size: var(--fs-base);
		color: var(--color-text-muted);
		background: var(--color-bg);
		border-radius: var(--radius);
		padding: 0.75rem 1rem;
		margin: 0;
	}
	.resultats-provisoires {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		font-style: italic;
		margin: 0 0 0.6rem;
	}
	.winner .result-bar {
		background: var(--color-success);
	}
	.reponses-libres-list {
		grid-column: 1 / -1;
		padding: 0 0 0 1rem;
	}
	.reponse-libre-item {
		margin: 0.25rem 0;
		padding: 0.3rem 0.6rem;
		border-left: 3px solid var(--color-primary);
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		font-style: italic;
	}
</style>

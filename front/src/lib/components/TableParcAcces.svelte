<!--
  **La table du parc d'accès** — une ligne par badge, avec ses gestes.

  ## Pourquoi ce composant (14/09/2026, #953)

  `BadgesCopropriete` garde ce qui est à lui : les filtres, la recherche, l'état
  de saisie et les trois gestes. La table, elle, rend des lignes — et le plafond
  de modularité a désigné la césure quand les gestes l'ont fait franchir les 500
  lignes.

  ⚠️ **Les styles partent avec le balisage**, c'est la seule façon qu'ils
  s'appliquent : Svelte scope le style au composant qui REND. Les laisser
  derrière les aurait rendus inertes — c'est la panne des pastilles nues de la
  v2.67.11.

  ## Ce qu'il ne décide pas

  Ni le tri, ni les droits, ni ce qu'un geste déclenche : il ÉMET, l'écran
  décide. Une table qui saurait supprimer aurait besoin de connaître les droits,
  et la règle vivrait alors à deux endroits.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import MentionPersonneExterieure from '#lib/components/MentionPersonneExterieure.svelte';
	import Infobulle from '#lib/components/Infobulle.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { createEventDispatcher } from 'svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';
	import type { AccesAdmin } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import { fmtDateShort, fmtDatetime } from '#lib/date.ts';

	type Ligne = AccesAdmin & { type: string };

	const dispatch = createEventDispatcher<{
		trier: string;
		editer: Ligne;
		supprimer: Ligne;
	}>();

	export let lignes: Ligne[] = [];
	export let labelType: Record<string, string> = {};
	export let triCol = 'porteur';
	export let triAsc = true;
	/** La ligne dont la correction est ouverte — `type-id`, ou `null`. */
	export let editId: string | null = null;
	/**  🔒 Le droit de supprimer, décidé par l'écran et relayé tel quel.
	 *
	 *   ⚠️ La table ne lit PAS le magasin d'authentification : elle rendrait alors
	 *   une décision d'accès, et il y aurait deux endroits où la lire. */
	export let estAdmin = false;

	/** Sept colonnes de données et celle des gestes : la largeur d'une ligne pleine. */
	const NB_COLONNES = 8;
</script>

<div class="table-wrap bc-cadre">
	<table class="table table-parc">
		<thead>
			<!--  🔴 De vrais `<button>` dans les `<th>` : un `<th>` cliquable sans
			      bouton n'est ni atteignable au clavier ni annoncé comme
			      actionnable (`CLAUDE.md`, règle 3). `aria-sort` dit au lecteur
			      d'écran ce que la flèche montre à l'œil. -->
			<tr>
				{#each [['type', $t('Type')], ['code', $t('Code')], ['porteur', $t('Porteur')], ['lot', $t('Lot')], ['acces', $t('Accès')], ['statut', $t('Statut')], ['modifie', $t('Modifié')]] as [col, libelle] (col)}
					<th aria-sort={triCol === col ? (triAsc ? 'ascending' : 'descending') : 'none'}>
						<button type="button" class="th-tri" on:click={() => dispatch('trier', col)}>
							{libelle}<span class="th-fleche" aria-hidden="true">
								{triCol === col ? (triAsc ? '▲' : '▼') : ''}
							</span>
						</button>
					</th>
				{/each}
				<!--  La colonne des gestes ne se trie pas : elle ne porte pas de
				      donnée. Son en-tête reste vide plutôt que de s'intituler
				      « Actions » — le libellé n'apprend rien et prend la place. -->
				<th aria-label={$t('Actions')}></th>
			</tr>
		</thead>
		<tbody>
			{#each lignes as a (a.type + a.id)}
				{@const enCorrection = editId === `${a.type}-${a.id}`}
				<!--  Le commentaire n'a pas de colonne : il prend sa propre ligne, sous
				      l'accès, et seulement s'il est rempli (18/12/2026). En correction,
				      le formulaire le montre déjà : la ligne se tait. -->
				{@const commentaire = enCorrection ? '' : (a.commentaire?.trim() ?? '')}
				<tr class:bc-suivie={!!commentaire}>
					<td>{labelType[a.type]}</td>
					<td class="bc-code">{a.code}</td>
					<td>
						{a.porteur_nom}
						{#if a.chez_locataire}
							<span class="badge badge-blue bc-pastille">{$t('Chez le locataire')}</span>
						{/if}
						<!--  Nommé par le fichier des lots, faute de compte : il ne voit pas ce
						      badge. Une pastille, plus une mention collée au nom (16/12/2026). -->
						{#if a.porteur_sans_compte}
							<span class="badge badge-gray bc-pastille">{$t('Sans compte')}</span>
						{/if}
						<!--  L'entreprise qui le détient (18/12/2026) : ni lot ni compte. -->
						{#if a.prestataire_id}
							<span class="badge badge-gray bc-pastille">{$t('Prestataire')}</span>
						{/if}
						<!--  La personne extérieure à qui le lot l'a confié (#3777). -->
						<MentionPersonneExterieure personne={a.personne_exterieure} />
					</td>
					<td>{a.lot_libelle ?? '—'}</td>
					<!--  🔹 `BadgePerimetre` : le composant qui rend ce badge partout
					      ailleurs. Il ne rend RIEN quand le périmètre est vide — et
					      un accès vide veut dire « on ne sait pas », ce que le tiret
					      dit mieux qu'une pastille. -->
					<td>
						<BadgePerimetre libelle={a.perimetre_libelle}>
							<span class="bc-vide">—</span>
						</BadgePerimetre>
						<!--  Une exception décidée par le conseil (18/12/2026) : ce que l'objet
						      ouvre s'écarte exprès de la règle de la copropriété. -->
						{#if a.exception_cs}
							<span class="badge badge-orange bc-pastille">{$t('Exception CS')}</span>
						{/if}
					</td>
					<td>
						<Badge teinte={statutAccesBadge(a.statut)}>{$t(statutAccesLabel(a.statut))}</Badge>
					</td>
					<!--  La dernière modification par une personne (conseil ou porteur) ; vide
					      si personne n'y a touché depuis sa création. L'heure et son auteur en
					      infobulle (18/12/2026) — au toucher aussi ; l'heure seule au survol
					      quand l'auteur n'est pas connu (avant cette date). -->
					<td class="bc-date">
						{#if a.modifie_le && a.modifie_par_nom}
							{@const qui = $t('Modifié le {date} par {nom}', {
								date: fmtDatetime(a.modifie_le),
								nom: a.modifie_par_nom,
							})}
							<Infobulle libelle={qui} titre={qui}>
								<time datetime={a.modifie_le}>{fmtDateShort(a.modifie_le)}</time>
								<svelte:fragment slot="bulle">{qui}</svelte:fragment>
							</Infobulle>
						{:else if a.modifie_le}
							<time datetime={a.modifie_le} title={fmtDatetime(a.modifie_le)}>
								{fmtDateShort(a.modifie_le)}
							</time>
						{/if}
					</td>
					<!--  Crayon puis corbeille, au trait — l'ordre arrêté par la carte de ticket. La
					      corbeille n'apparaît que pour l'admin : l'écran dit alors
					      la même chose que le serveur, ni plus ni moins. -->
					<td class="bc-gestes">
						<div class="bc-gestes-rangee">
							<button
								class="btn-icon btn-icon-edit"
								type="button"
								title={$t('Corriger cet accès')}
								aria-label={$t('Corriger cet accès')}
								aria-pressed={editId === `${a.type}-${a.id}`}
								on:click={() => dispatch('editer', a)}
							>
								<IconeAction icone="pencil" />
							</button>
							{#if estAdmin}
								<button
									class="btn-icon btn-icon-danger"
									type="button"
									title={$t('Supprimer définitivement')}
									aria-label={$t('Supprimer définitivement')}
									on:click={() => dispatch('supprimer', a)}
								>
									<IconeAction icone="trash-2" />
								</button>
							{/if}
						</div>
					</td>
				</tr>
				{#if commentaire}
					<!--  Le commentaire du conseil — lu par lui seul (18/12/2026) — sur toute
					      la largeur : une colonne prenait la place des autres pour des
					      lignes qui, le plus souvent, n'en ont pas. Le filet de l'accès
					      passe sous lui (`bc-suivie`) : l'accès et son commentaire font
					      un seul bloc. -->
					<tr class="bc-ligne-commentaire">
						<td colspan={NB_COLONNES} class="bc-commentaire">
							<div class="bc-commentaire-texte">
								<span aria-hidden="true">💬</span>
								<span class="sr-only">{$t('Commentaire')}</span>
								{commentaire}
							</div>
						</td>
					</tr>
				{/if}
				{#if enCorrection}
					<!--  🔴 La correction s'ouvre À LA PLACE de l'objet — ici, sous sa
					      ligne, sur toute la largeur. La règle dit « dans la carte, à
					      la place de son corps » ; une ligne de tableau n'a pas de
					      corps, et la ligne suivante est ce qui s'en approche le plus
					      sans déplacer ce qu'on regarde (`ux-patterns` §14 ter).
					      Aucune `cle` n'est nécessaire : rien n'a bougé. -->
					<tr>
						<td colspan={NB_COLONNES} class="bc-edition">
							<slot name="edition" />
						</td>
					</tr>
				{/if}
			{/each}
		</tbody>
	</table>
</div>

<style>
	/*  La cellule reste une cellule : en `display: flex`, elle sortait du tableau,
	    ne prenait plus la hauteur de sa ligne et décalait le filet (#3695). La
	    rangée de gestes vit DANS la cellule. 🔒 `npm run lint:cellules`. */
	.bc-gestes {
		white-space: nowrap;
	}
	.bc-gestes-rangee {
		display: flex;
		gap: 0.3rem;
	}
	.bc-vide {
		color: var(--color-text-muted);
	}
	.bc-edition {
		background: var(--color-bg);
		padding: 0.75rem 1rem;
	}
	.th-tri {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		background: none;
		border: 0;
		padding: 0;
		font: inherit;
		color: inherit;
		cursor: pointer;
	}
	.th-fleche {
		font-size: 0.7em;
	}
	.bc-code {
		font-family: monospace;
	}
	.bc-date {
		white-space: nowrap;
	}
	/*  L'accès suivi de son commentaire perd son filet : il passe sous le
	    commentaire, qui se colle à la ligne qu'il complète. */
	.bc-suivie > td {
		border-bottom: 0;
	}
	/*  `white-space: normal` : sur un téléphone, les cellules du tableau sont en
	    `nowrap` (`normes.css`) — le commentaire, lui, revient à la ligne. */
	.bc-commentaire {
		padding-top: 0;
		color: var(--color-text-muted);
		font-size: var(--fs-sm);
		white-space: normal;
		overflow-wrap: anywhere;
	}
	/*  Sur un téléphone, le tableau DÉFILE (`normes.css`) : la cellule prend sa
	    largeur, pas celle de l'écran, et le commentaire sortait à moitié du
	    cadre. Le texte se tient à la largeur VISIBLE du cadre (`cqi`, le cadre
	    est un conteneur) et reste collé à son bord gauche quand on fait défiler. */
	.bc-cadre {
		container-type: inline-size;
	}
	.bc-commentaire-texte {
		position: sticky;
		left: 0;
		max-width: calc(100cqi - 1.5rem);
	}
	/*  Le survol éclaire le bloc entier, par l'une ou l'autre de ses deux lignes. */
	@media (hover: hover) and (pointer: fine) {
		.bc-suivie:hover + .bc-ligne-commentaire,
		.bc-suivie:has(+ .bc-ligne-commentaire:hover) {
			background: var(--color-bg);
		}
	}
	.bc-pastille {
		font-size: var(--fs-2xs);
		margin-left: 0.35rem;
	}
	.table-parc {
		font-size: var(--fs-md);
	}
</style>

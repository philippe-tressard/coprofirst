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

  ## Une ligne par porteur (31/12/2026)

  Classée par porteur, la table se plie : la ligne du porteur, puis ses badges et ses
  télécommandes ensemble. Le pliage vit DANS le tableau, pas dans des `SectionRepliee` : une
  table par porteur aurait des colonnes qui ne s'alignent plus, et un en-tête de tri répété.

  ## Ce qu'il ne décide pas

  Ni le tri, ni le porteur ouvert, ni les droits, ni ce qu'un geste déclenche : il ÉMET, l'écran
  décide. Une table qui saurait supprimer aurait besoin de connaître les droits,
  et la règle vivrait alors à deux endroits.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import PorteurAcces from '#lib/components/PorteurAcces.svelte';
	import Infobulle from '#lib/components/Infobulle.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { createEventDispatcher } from 'svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import LigneNoteAcces from '#lib/components/LigneNoteAcces.svelte';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';
	import Compte from '#lib/components/Compte.svelte';
	import { enVueSiDeplace } from '#lib/accordeon.ts';
	import type { GroupeParc, LigneParc as Ligne } from '#lib/parc-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { fmtDateShort, fmtDatetime } from '#lib/date.ts';

	const dispatch = createEventDispatcher<{
		trier: string;
		plier: string;
		editer: Ligne;
		supprimer: Ligne;
	}>();

	/** Un groupe par porteur, ou un seul sans clé : la liste entière (`grouperParc`). */
	export let groupes: GroupeParc[] = [];
	/** La clé du porteur dont on lit les badges, ou `null`. */
	export let porteurOuvert: string | null = null;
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

	//  `edite` se passe en argument : nommé dans la fonction seulement, Svelte ne relirait pas
	//  le gabarit quand il change.
	const enCorrectionIci = (g: GroupeParc, edite: string | null) =>
		g.lignes.some((a) => edite === `${a.type}-${a.id}`);

	function plier(e: MouseEvent, cle: string) {
		const emettre = () => dispatch('plier', cle);
		//  Le porteur qui se replie au-dessus emporte celui qu'on vient de toucher.
		if (cle === porteurOuvert) emettre();
		else enVueSiDeplace(e.currentTarget as Element, emettre);
	}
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
			{#each groupes as g (g.cle)}
				<!--  Une correction ouverte garde son porteur ouvert : la replier perdrait la
				      saisie (exception du n° 17). -->
				{@const ouvert = g.cle === null || g.cle === porteurOuvert || enCorrectionIci(g, editId)}
				{#if g.cle !== null}
					{@const cle = g.cle}
					<tr class="bc-porteur">
						<td colspan={NB_COLONNES}>
							<button
								type="button"
								class="bc-plier cible-defilement"
								aria-expanded={ouvert}
								on:click={(e) => plier(e, cle)}
							>
								<span class="bc-nom">{g.nom === '—' ? $t('Porteur non renseigné') : g.nom}</span>
								<Compte n={g.lignes.length} />
								<span class="bc-chevron" aria-hidden="true">▼</span>
							</button>
						</td>
					</tr>
				{/if}
				{#if ouvert}
					{#each g.lignes as a (a.type + a.id)}
						{@const enCorrection = editId === `${a.type}-${a.id}`}
						<!--  Le commentaire n'a pas de colonne : il prend sa propre ligne, sous
						      l'accès, et seulement s'il est rempli (18/12/2026) ; la note pour
						      l'occupant de même (21/12/2026). En correction, le formulaire les
						      montre déjà : les lignes se taisent. -->
						{@const commentaire = enCorrection ? '' : (a.commentaire?.trim() ?? '')}
						{@const note = enCorrection ? '' : (a.note_occupant?.trim() ?? '')}
						<tr class:bc-suivie={!!(commentaire || note)}>
							<td>{labelType[a.type]}</td>
							<td class="bc-code">{a.code}</td>
							<td>
								<!--  Le nom et ce qui le nuance — locataire, sans compte, prestataire,
								      personne extérieure : `PorteurAcces`, lu aussi par la fiche du conseil. -->
								<PorteurAcces acces={a} />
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
							<LigneNoteAcces
								colonnes={NB_COLONNES}
								symbole="💬"
								libelle={$t('Commentaire du conseil')}
								texte={commentaire}
								suivie={!!note}
							/>
						{/if}
						{#if note}
							<!--  La note pour l'occupant, nommée : le conseil la distingue de son
							      commentaire, puisque l'occupant la lit. -->
							<LigneNoteAcces
								colonnes={NB_COLONNES}
								symbole="📝"
								libelle={$t("Pour l'occupant :")}
								libelleVisible
								texte={note}
							/>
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
	    commentaire, qui se colle à la ligne qu'il complète (`LigneNoteAcces`). */
	.bc-suivie > td {
		border-bottom: 0;
	}
	/*  Le cadre est le conteneur que `LigneNoteAcces` mesure (`100cqi`) : sur un
	    téléphone, le tableau défile, et le texte se tient à la largeur visible. */
	.bc-cadre {
		container-type: inline-size;
	}
	/*  Le survol éclaire le bloc entier, par l'une ou l'autre de ses deux lignes. */
	@media (hover: hover) and (pointer: fine) {
		.bc-suivie:hover + :global(.ligne-note),
		.bc-suivie:has(+ :global(.ligne-note:hover)) {
			background: var(--color-bg);
		}
	}
	/*  La ligne d'un porteur : la cellule cède sa marge au bouton, cliquable sur toute la
	    largeur. Sur un téléphone le tableau défile, et le bouton se tient à la largeur
	    VISIBLE, comme le texte de `LigneNoteAcces`. */
	.bc-porteur > td {
		padding: 0;
	}
	.bc-plier {
		position: sticky;
		left: 0;
		display: flex;
		align-items: center;
		gap: 0.6rem;
		width: 100cqi;
		padding: 0.6rem 0.75rem;
		background: none;
		border: 0;
		font: inherit;
		font-weight: 600;
		color: inherit;
		text-align: left;
		white-space: normal;
		cursor: pointer;
	}
	.bc-nom {
		flex: 1;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.bc-chevron {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		transition: transform var(--duree-geste) var(--ease-out);
	}
	.bc-plier[aria-expanded='true'] .bc-chevron {
		transform: scaleY(-1);
	}
	/*  La marge des cellules du téléphone (`normes.css`), et la cible tactile. */
	@media (max-width: 767px) {
		.bc-plier {
			min-height: 44px;
			padding: 0.4rem 0.5rem;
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

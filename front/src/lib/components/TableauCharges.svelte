<!--
  **Mes charges selon le règlement** — le tableau croisé de « Mes lots » (#2251, maquette A
  arbitrée le 25/10/2026).

  Une ligne par clé, une colonne par lot (« Logement 15 », « Cave 417 », « Parking 450 »),
  puis le total et le pourcentage. Sous chaque clé, ce qu'elle finance selon le règlement
  (« Escalier A' — l'escalier qui dessert les deux niveaux de sous-sol ») et combien de lots
  y contribuent. Il remplace trois rendus redondants — le total par clé, le tableau de
  chaque lot, la phrase de la carte — qui ne nommaient pas les lots.

  - Un seul lot : pas de colonne « Total », elle redirait la colonne du lot.
  - Sur téléphone (moins de 768 px), dès deux lots : une clé par bloc — le total, ce
    qu'elle finance, puis la part de chaque lot dessous —, sans défilement de côté. À deux
    lots, le tableau poussait les parts hors de la carte (#3976).
  - Le lot choisi dans les pastilles de l'écran (`lotChoisi`) a sa colonne surlignée, ou sa
    part dans chaque bloc au téléphone, sans rien cliquer (#4034). C'est le LOT qui est
    désigné, jamais sa nature : deux parkings ont chacun leur pastille et leur colonne.
  - L'écart d'une clé (ses parts ne font pas le dénominateur) se dit UNE fois, sous le
    tableau, par la note du serveur : il concerne la copropriété, pas la part du lecteur.
  - La mention sous le tableau dit ce que vaut ce tableau : une lecture du règlement ; ce
    que l'on paie, seul le syndic le dit (demandé le 25/10/2026) — et où le joindre.
  - Aligné sur l'appel de fonds (#2252) : sous chaque clé, son libellé chez le syndic quand
    le conseil l'a saisi ; les clés que le syndic n'appelle pas en ce moment passent dans un
    bloc replié, avec leur part — repliées, jamais cachées.

  Rien n'est calculé ici : le serveur sert le tableau rangé et additionné
  (`GET /lots/mes-charges`, `api/app/utils/tableau_charges.py`, #2507) — l'app iOS le lit
  aussi. Rien ne s'affiche sans part lisible (un locataire reçoit un tableau vide) ; un
  échec se dit, il ne se rend pas comme une absence de charges.
-->
<script lang="ts">
	import { onMount, tick } from 'svelte';
	import BlocDeCle from '#lib/components/BlocDeCle.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { AVIS_CHARGES, FICHE_DU_SYNDIC, partDuLot } from '#lib/charges-lots.ts';
	import { lots as lotsApi, type TableauDesCharges } from '#lib/api/index.ts';
	import { essayer } from '#lib/chargement.ts';
	import { fmtNombre, fmtPartEnPourcent } from '#lib/utils.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Le lot choisi à l'écran — `null` là où aucune pastille ne le choisit. */
	export let lotChoisi: number | null = null;

	const VIDE: TableauDesCharges = { colonnes: [], lignes: [], non_appelees: [] };
	let tableau: TableauDesCharges = VIDE;
	let erreur = '';
	onMount(async () => {
		[tableau, erreur] = await essayer(lotsApi.mesCharges(), VIDE);
	});

	$: plusieurs = tableau.colonnes.length > 1;
	$: notes = [...tableau.lignes, ...tableau.non_appelees].filter((l) => l.note);

	//  Un seul lot : sa colonne est la seule, la surligner ne désignerait rien.
	$: surligne = plusieurs ? lotChoisi : null;

	//  Beaucoup de lots dans une fenêtre étroite : le tableau défile dans sa carte, et la
	//  colonne choisie y est amenée — sans toucher au défilement de la page.
	let cadre: HTMLElement | undefined;
	$: if (cadre && surligne !== null) amenerColonne(cadre);
	async function amenerColonne(c: HTMLElement) {
		await tick();
		const colonne = c.querySelector<HTMLElement>('th.surligne');
		if (!colonne) return;
		const { offsetLeft: gauche, offsetWidth: largeur } = colonne;
		c.scrollLeft = Math.min(gauche, Math.max(c.scrollLeft, gauche + largeur - c.clientWidth));
	}

	//  Un seul lot : sa colonne porte la part entière (« 218/10 006 »), faute de Total.
	const part = (n: number | undefined, sur: number | null) =>
		n === undefined ? '—' : sur ? `${fmtNombre(n)}/${fmtNombre(sur)}` : fmtNombre(n);
</script>

{#if erreur}
	<p class="aide" role="alert">
		{$t('Le tableau de vos charges n’a pas pu être chargé : {erreur}', { erreur })}
	</p>
{:else if tableau.lignes.length || tableau.non_appelees.length}
	<section
		id="mes-charges"
		class="card mes-charges"
		class:en-blocs={plusieurs}
		aria-labelledby="titre-mes-charges"
	>
		<h2 id="titre-mes-charges" class="section-title">
			{$t('Mes charges selon le règlement')}
		</h2>
		<p class="aide">
			{plusieurs
				? $t(
						'Votre part de chaque clé de charges, lot par lot, et le total pour l’ensemble de vos lots.',
					)
				: $t('Votre part de chaque clé de charges.')}
		</p>

		<div class="table-wrap vue-tableau" bind:this={cadre}>
			<table class="table charges">
				<thead>
					<tr>
						<th scope="col">{$t('Clé de charges')}</th>
						{#each tableau.colonnes as col (col.lot_id)}
							<th
								scope="col"
								class="nombre"
								class:surligne={surligne === col.lot_id}
								aria-current={surligne === col.lot_id ? 'true' : undefined}
							>
								{col.nom}
							</th>
						{/each}
						{#if plusieurs}<th scope="col" class="nombre">{$t('Total')}</th>{/if}
						<th scope="col" class="nombre">%</th>
					</tr>
				</thead>
				<tbody>
					{#each tableau.lignes as l (l.cle)}
						<tr>
							<th scope="row">
								<span class="cle">{l.libelle}</span>
								{#if l.description}<span class="finance">{l.description}</span>{/if}
								{#if l.libelle_syndic}<span class="finance">
										{$t('Sur l’appel de fonds : {libelle}', { libelle: l.libelle_syndic })}
									</span>{/if}
								{#if l.nb_lots > 1}<span class="contributeurs">
										{$t('{n} lots y contribuent', { n: fmtNombre(l.nb_lots) })}
									</span>{/if}
							</th>
							{#each tableau.colonnes as col (col.lot_id)}
								<td
									class="nombre"
									class:absent={partDuLot(l, col.lot_id) === undefined}
									class:surligne={surligne === col.lot_id}
								>
									{part(partDuLot(l, col.lot_id), plusieurs ? null : l.denominateur)}
								</td>
							{/each}
							{#if plusieurs}
								<td class="nombre total">{fmtNombre(l.total)}/{fmtNombre(l.denominateur)}</td>
							{/if}
							<td class="nombre">{fmtPartEnPourcent(l.total, l.denominateur)}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		<!--  Sur téléphone, dès deux lots : une clé par bloc (la classe `en-blocs`
		      bascule l'affichage, sans second chargement). -->
		<ul class="vue-blocs">
			{#each tableau.lignes as l (l.cle)}
				<li><BlocDeCle ligne={l} colonnes={tableau.colonnes} lotChoisi={surligne} /></li>
			{/each}
		</ul>

		{#if tableau.non_appelees.length}
			<details class="non-appelees">
				<summary>
					{$t('Prévues au règlement, non appelées actuellement ({n})', {
						n: tableau.non_appelees.length,
					})}
				</summary>
				<p class="aide">
					{$t(
						'Le syndic n’appelle pas ces clés en ce moment : elles ne figurent pas sur votre appel de fonds. Votre part, celle de l’acte, reste la même le jour où il les appelle.',
					)}
				</p>
				<ul class="blocs">
					{#each tableau.non_appelees as l (l.cle)}
						<li><BlocDeCle ligne={l} colonnes={tableau.colonnes} lotChoisi={surligne} /></li>
					{/each}
				</ul>
			</details>
		{/if}

		{#each notes as l (l.cle)}
			<p class="aide note"><Icon name="file-text" size={16} />« {l.libelle} » : {l.note}</p>
		{/each}
		<p class="aide note"><Icon name="help-circle" size={16} />{$t(AVIS_CHARGES)}</p>
		<p class="aide note">
			<Icon name="mail" size={16} /><PhraseBalisee
				phrase={$t('Une question sur un montant ? {contact}')}
				liens={{ contact: { href: FICHE_DU_SYNDIC, texte: $t('Contacter le syndic') } }}
			/>
		</p>
	</section>
{/if}

<style>
	.mes-charges {
		margin-bottom: 1rem;
	}
	/*  `normes.css` ne fait défiler qu'au téléphone : ici, dès que les lots sont nombreux. */
	.vue-tableau {
		overflow-x: auto;
		position: relative;
	}
	.charges tbody th {
		text-align: left;
		text-transform: none;
		background: transparent;
		color: var(--color-text);
		font-weight: 500;
		font-size: var(--fs-base);
		vertical-align: top;
		/*  Au téléphone, `normes.css` rend les cellules insécables : la description prenait
		    toute la carte et poussait la part dehors, même à un seul lot (#3976). */
		white-space: normal;
	}
	.nombre {
		text-align: right;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	/*  Un nom courant peut être long (#3959) : l'intitulé d'un lot passe à la ligne, seuls
	    les nombres restent insécables. */
	.charges thead .nombre {
		white-space: normal;
		overflow-wrap: break-word;
	}
	.total {
		font-weight: 600;
	}
	.absent {
		color: var(--color-text-muted);
	}
	/*  Le lot choisi dans les pastilles : un aplat, et jamais la couleur seule — la colonne est
	    encadrée d'un trait et ses valeurs sont en gras. */
	.surligne {
		background: var(--color-primary-light);
		font-weight: 700;
		border-inline: 2px solid var(--color-primary);
		transition: background-color var(--duree-apparition) var(--ease-out);
	}
	thead .surligne {
		border-top: 2px solid var(--color-primary);
	}
	tbody tr:last-child .surligne {
		border-bottom: 2px solid var(--color-primary);
	}
	.cle {
		font-weight: 600;
	}
	.finance,
	.contributeurs {
		display: block;
		font-weight: 400;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		line-height: 1.4;
		margin-top: 0.15rem;
	}
	.contributeurs {
		font-size: var(--fs-xs);
	}
	.note {
		display: flex;
		gap: 0.4rem;
		align-items: flex-start;
		margin: 0.6rem 0 0;
	}
	.vue-blocs,
	.blocs {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.vue-blocs {
		display: none;
	}
	.vue-blocs li,
	.blocs li {
		padding: 0.6rem 0;
		border-bottom: 1px solid var(--color-border);
	}
	.non-appelees {
		margin-top: 0.75rem;
	}
	.non-appelees summary {
		cursor: pointer;
		font-weight: 600;
		font-size: var(--fs-sm);
	}
	.non-appelees .aide {
		margin: 0.4rem 0 0;
	}
	@media (max-width: 767px) {
		.en-blocs .vue-tableau {
			display: none;
		}
		.en-blocs .vue-blocs {
			display: block;
		}
	}
</style>

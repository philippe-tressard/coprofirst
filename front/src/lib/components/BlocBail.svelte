<!--
  **Un bail, sous la personne qu'il concerne** : son lot, ses dates, ses badges, son
  inventaire et son historique (#3974). Un seul bloc pour les trois écrans — Espace CS ›
  Baux, « Gestion locative » du bailleur, « Mes lots » du locataire : ils ne diffèrent que
  par ce qu'on y peut faire, que l'appelant pose dans `gestes`. Le locataire n'en pose aucun
  et passe `modifiable` à faux : il lit.

  Il se plie quand l'appelant le demande (`surBascule`, #4364) : sous un locataire de la liste
  des baux, un lot ouvert à la fois. « Mes lots » du locataire ne le demande pas : il n'a que
  ses lots, et les lit d'un coup.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import GesteCommente from '#lib/components/GesteCommente.svelte';
	import HistoriquePlie from '#lib/components/HistoriquePlie.svelte';
	import InventaireBail from '#lib/components/InventaireBail.svelte';
	import LignesHistoriqueBail from '#lib/components/LignesHistoriqueBail.svelte';
	import type { GesteBail, ObjetRemis } from '#lib/api/index.ts';
	import { enVueApresRendu } from '#lib/accordeon.ts';
	import { bailEnCours, entreeDuBail } from '#lib/bail.ts';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { fmtDateShort } from '#lib/date.ts';
	import { safeHtml } from '#lib/sanitize.ts';
	import { t } from '#lib/i18n/index.ts';

	export let bail: {
		id: number;
		statut: string;
		date_entree: string;
		date_entree_connue: boolean;
		date_sortie_prevue: string | null;
		date_sortie_reelle: string | null;
		notes?: string | null;
		objets: ObjetRemis[];
	};
	/**  « Bât. 1 / Logement 321 (lot 312) » (`lotSitue`) — vide tant que le lot n'est pas lu. */
	export let lieu = '';
	/**  À côté du lot, plié compris : le bailleur, quand les lots de la personne en ont plusieurs. */
	export let precision = '';
	/**  Déplié ? N'a de sens qu'avec `surBascule`, qui fait du nom du lot un bouton. */
	export let ouvert = true;
	export let surBascule: (() => void) | null = null;
	/**  L'état du bail, quand l'en-tête de la carte ne suffit pas à le dire. */
	export let avecStatut = false;
	export let modifiable = false;
	/**  Lit l'historique — la route du bailleur, du conseil ou du locataire. */
	export let historique: (bailId: number) => Promise<GesteBail[]>;
	/**  Laisse un commentaire daté — la route du bailleur, du conseil ou du locataire (#4055). */
	export let commenter: (bailId: number, commentaire: string) => Promise<unknown>;
	export let onObjets: (objets: ObjetRemis[]) => void = () => {};
	/**  Les boutons de la ligne du lot. */
	export let gestes: Snippet | undefined = undefined;
	/**  Le geste ouvert DANS la carte (#889). */
	export let enPlace: Snippet | undefined = undefined;
	/**  Entre les dates et l'inventaire : les caractéristiques du lot, les badges. */
	export let details: Snippet | undefined = undefined;

	let commente = false;
	let revision = 0;
	let racine: HTMLElement;

	//  Ce qui a été ouvert reste en place, masqué : un commentaire en cours n'est pas perdu.
	let vu = false;
	$: if (ouvert) vu = true;

	function plier() {
		const ouvre = !ouvert;
		surBascule?.();
		if (ouvre) enVueApresRendu(racine);
	}
</script>

<div class="bloc-bail cible-defilement" class:plie={!ouvert} bind:this={racine}>
	<div class="entete-bail">
		<div class="lot-bail">
			{#if surBascule}
				<button type="button" class="plier" aria-expanded={ouvert} on:click={plier}>
					<span class="chevron" class:open={ouvert} aria-hidden="true">›</span>
					<span class="lbc-lot-badge">{lieu || $t('Lot')}</span>
				</button>
			{:else if lieu}
				<span class="lbc-lot-badge">{lieu}</span>
			{/if}
			{#if precision}<span class="text-muted-sm">{precision}</span>{/if}
			{#if avecStatut}<BadgeStatutBail statut={bail.statut} compact />{/if}
		</div>
		<!--  Les gestes du bail, ensemble à droite : trois enfants d'un `space-between`
		      posaient « Terminer » au milieu de la ligne. -->
		{#if gestes && ouvert}<div class="gestes-bail">{@render gestes()}</div>{/if}
	</div>

	{#if ouvert || vu}
		<div hidden={!ouvert}>
			{@render enPlace?.()}

			<div class="dates-bail">
				<span><strong>{$t('Entrée :')}</strong> {entreeDuBail(bail, $t, fmtDateShort)}</span>
				<span>
					<strong>{$t('Sortie prévue :')}</strong>
					{fmtDateShort(bail.date_sortie_prevue)}
				</span>
				{#if bail.date_sortie_reelle}
					<span>
						<!--  Sur un bail en cours, c'est un départ à venir (#4132), ce jour compris. -->
						{#if bailEnCours(bail)}
							<PhraseBalisee
								phrase={$t('{sortie} {date} inclus', {
									date: fmtDateShort(bail.date_sortie_reelle),
								})}
								gras={{ sortie: $t('Sortie enregistrée :') }}
							/>
						{:else}
							<strong>{$t('Sortie réelle :')}</strong> {fmtDateShort(bail.date_sortie_reelle)}
						{/if}
					</span>
				{/if}
			</div>

			{#if bail.notes}
				<div class="rich-content notes-bail">
					{@html safeHtml(bail.notes)}
				</div>
			{/if}

			{@render details?.()}

			<InventaireBail
				bailId={bail.id}
				objets={bail.objets}
				{modifiable}
				on:change={(e) => onObjets(e.detail)}
			/>

			<HistoriquePlie
				{revision}
				titre={$t('📁 Historique du bail')}
				titreVide={$t(
					'Aucun geste enregistré. Ceux d’avant la mise en service de cet historique n’y figurent pas.',
				)}
				charger={() => historique(bail.id)}
			>
				{#snippet liste(lignes: GesteBail[])}
					<LignesHistoriqueBail {lignes} />
				{/snippet}
			</HistoriquePlie>
			{#if commente}
				<div class="commenter">
					<GesteCommente
						requis
						libelle={$t('Ajouter le commentaire')}
						succes={$t('Commentaire ajouté')}
						envoyer={(texte) => commenter(bail.id, texte)}
						onAnnuler={() => (commente = false)}
						onFait={() => {
							commente = false;
							revision += 1;
						}}
					/>
				</div>
			{:else}
				<button class="btn btn-xs btn-outline commenter" on:click={() => (commente = true)}>
					💬 {$t('Ajouter un commentaire')}
				</button>
			{/if}
		</div>
	{/if}
</div>

<style>
	.bloc-bail {
		border-top: 1px solid var(--color-border);
		padding-top: 1rem;
		margin-top: 1rem;
	}
	.entete-bail {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 0.6rem;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.bloc-bail.plie .entete-bail {
		margin-bottom: 0;
	}
	/*  Le nom du lot EST le bouton : pas de cadre à lui, la pastille le dessine déjà. */
	.plier {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.2rem 0;
		border: none;
		background: none;
		color: inherit;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}
	@media (hover: hover) and (pointer: fine) {
		.plier:hover .chevron {
			color: var(--color-primary);
		}
	}
	@media (max-width: 480px) {
		.plier {
			min-height: 44px;
		}
	}
	.gestes-bail {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.lot-bail {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.dates-bail {
		display: flex;
		gap: 0.5rem 2rem;
		font-size: var(--fs-md);
		margin-bottom: 0.75rem;
		flex-wrap: wrap;
	}
	.notes-bail {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		margin-bottom: 0.75rem;
		font-style: italic;
	}
	.commenter {
		margin-top: 0.75rem;
	}
</style>

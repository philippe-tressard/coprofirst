<!--
  **La vue locataire de « Mes lots »** — ses baux, dans la carte de l'Espace CS › Baux
  (`BlocBail`), en lecture : le lot, les badges confiés, l'inventaire et l'historique ;
  puis les lots qu'il possède en propre (#3974).

  Extraite de `mon-lot/+page.svelte` le 01/10/2026 (#779), en pendant de
  `LotsBailleur` : la page choisit la vue selon le rôle, chaque vue rend la
  sienne. Au passage, deux copies ont rejoint leur source :

  - le badge du bail était recomposé ici — « Bail actif », TOUJOURS vert, et
    `statut.replace('_', ' ')` sinon. Un bail en cours de sortie y serait sorti
    vert et mal libellé ; il passe par `BadgeStatutBail` (`lint:statut-recalcule`) ;
  - les caractéristiques du lot, écrites deux fois ici et une fois dans la
    page, passent par `CaracteristiquesLot` (`lint:caracteristiques-lot`).
-->
<script lang="ts">
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import CaracteristiquesLot from '#lib/components/CaracteristiquesLot.svelte';
	import PlanDuLot from '#lib/components/plan-lots/PlanDuLot.svelte';
	import BadgesDuBail from '#lib/components/BadgesDuBail.svelte';
	import BauxSupprimes from '#lib/components/BauxSupprimes.svelte';
	import ChargementPartiel from '#lib/components/ChargementPartiel.svelte';
	import BlocBail from '#lib/components/BlocBail.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import TableauCharges from '#lib/components/TableauCharges.svelte';
	import QuestionsLocation from '#lib/components/QuestionsLocation.svelte';
	import { bailleur, type Location, type MonLot, type NiveauATracer } from '#lib/api/index.ts';
	import { TITRE_ARCHIVES } from '#lib/archives.ts';
	import { bauxParEtat, parCle } from '#lib/bail.ts';
	import { lotSitue } from '#lib/nom-lot.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Ses baux (`bailleur.mesLocations()`), terminés compris (#3974). */
	export let baux: Location[] = [];
	/** Non vide = ses baux n'ont pas pu être lus : l'écran n'en conclut pas qu'il n'en a pas (#4067). */
	export let erreurBaux = '';
	/** Ses lots : ceux qu'il LOUE (`type_lien` locataire) et ceux qu'il possède. */
	export let lots: MonLot[] = [];
	/** Les étages dessinés de ses lots (`plan.mesNiveaux`, #3990). */
	export let niveaux: NiveauATracer[] = [];
	export let erreurPlan = '';
	/** Appelé quand il vient de dire ce qu'il loue : la page relit ses lots. */
	export let onRattache: () => void = () => {};

	$: ({ actifs: enCours, termines } = bauxParEtat(baux));
	//  Sans bail, un lot loué se lit sur son lien (04/10/2026) : le locataire
	//  l'a déclaré lui-même, d'après le fichier des lots (`QuestionsLocation`).
	$: loues = lots.filter((l) => l.type_lien === 'locataire');
	//  Une seule carte de lot pour les deux listes ; celle des lots loués se tait
	//  quand un bail les montre déjà.
	$: sections = [
		{ titre: $t('🏠 Lots loués'), lots: enCours.length > 0 ? [] : loues, enPropre: false },
		{
			titre: $t('🏢 Lots en propriété'),
			lots: lots.filter((l) => l.type_lien !== 'locataire'),
			enPropre: true,
		},
	].filter((s) => s.lots.length > 0);
</script>

<!--  La carte de l'Espace CS › Baux, vue de l'autre côté : là, une personne qui loue et ses
      lots ; ici, un propriétaire et les lots qu'il loue à ce compte. En lecture. -->
{#snippet cartes(baux: Location[])}
	{#each parCle(baux, (b) => b.bailleur_cle) as groupe (groupe.cle)}
		<div class="card carte-bail">
			<div class="entete-proprietaire">
				<div>
					<div class="nom-proprietaire">
						{groupe.bail.bailleur_nom_affiche || $t('Propriétaire sans compte')}
					</div>
					<div class="text-muted-md">{$t('Votre propriétaire')}</div>
					{#if groupe.bail.bailleur_email}
						<div class="text-muted-md">
							📬 <a href="mailto:{groupe.bail.bailleur_email}">{groupe.bail.bailleur_email}</a>
						</div>
					{/if}
					{#if groupe.bail.bailleur_telephone}
						<div class="text-muted-md">📞 {groupe.bail.bailleur_telephone}</div>
					{/if}
				</div>
				<BadgeStatutBail statut={groupe.bail.statut} />
			</div>
			{#each groupe.baux as bail (bail.id)}
				<BlocBail
					{bail}
					lieu={lotSitue(bail.lot_batiment_situation, bail.lot_nom)}
					avecStatut={groupe.baux.length > 1}
					historique={bailleur.historiqueLocation}
				>
					{#snippet details()}
						<div class="caracteristiques">
							<CaracteristiquesLot
								typeComplet={bail.lot_libelle_type_complet}
								etageLibelle={bail.lot_etage_libelle_complet}
								superficie={bail.lot_superficie}
							/>
							<PlanDuLot
								lotId={bail.statut === 'termine' ? null : bail.lot_id}
								{niveaux}
								erreur={bail.statut === 'termine' ? '' : erreurPlan}
							/>
						</div>
						{#if bail.statut !== 'termine'}
							<BadgesDuBail
								{bail}
								acces={bail.acces}
								modifiable={false}
								vide={$t('Aucun Vigik ni télécommande ne vous a été confié pour ce lot.')}
							/>
						{/if}
					{/snippet}
				</BlocBail>
			{/each}
		</div>
	{/each}
{/snippet}

<ChargementPartiel erreur={erreurBaux} />
{#if enCours.length > 0}
	<div class="lots-section-label">
		🏠 {enCours.length > 1 ? $t('Lots loués') : $t('Lot loué')}
	</div>
	{@render cartes(enCours)}
{:else if loues.length === 0 && !erreurBaux}
	<QuestionsLocation {onRattache} />
{/if}

{#if termines.length > 0}
	<SectionRepliee titre={$t(TITRE_ARCHIVES)} compte={termines.length}>
		{@render cartes(termines)}
	</SectionRepliee>
{/if}
<BauxSupprimes charger={bailleur.mesLocationsSupprimees} />

{#each sections as section (section.titre)}
	<div class="lots-section-label" class:lots-en-propre={section.enPropre}>
		{section.titre} ({section.lots.length})
	</div>
	<!--  Les charges des lots qu'il possède (#2251) — ceux qu'il loue n'en montrent aucune. -->
	{#if section.enPropre}<div class="largeur-saisie">
			<TableauCharges />
		</div>{/if}
	{#each section.lots as lot (lot.id)}
		<div class="card largeur-saisie carte-lot">
			<h2 class="carte-lot-titre">{lotSitue(lot.batiment_situation, lot.nom_du_lot)}</h2>
			<CaracteristiquesLot
				typeComplet={lot.libelle_type_complet}
				etageLibelle={lot.etage_libelle_complet}
				superficie={lot.superficie}
				designation={lot}
			/>
			<PlanDuLot lotId={lot.id} {niveaux} erreur={erreurPlan} />
		</div>
	{/each}
{/each}

<style>
	.carte-lot {
		margin-bottom: 1.5rem;
	}
	.carte-lot-titre {
		font-size: var(--fs-xl);
		font-weight: 600;
		margin-bottom: 0.75rem;
	}
	.lots-en-propre {
		margin-top: 1.5rem;
	}
	.carte-bail {
		max-width: 900px;
		margin-bottom: 1.5rem;
		padding: 1.25rem;
	}
	.entete-proprietaire {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.5rem;
		overflow-wrap: anywhere;
	}
	.nom-proprietaire {
		font-weight: 700;
		font-size: var(--fs-xl);
	}
	.caracteristiques {
		margin-bottom: 0.75rem;
	}
</style>

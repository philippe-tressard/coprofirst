<!--
  **La vue bailleur de « Mes lots »** — les lots possédés, leurs locataires
  regroupés, et les lots vacants.

  Extraite de `mon-lot/+page.svelte` le 30/09/2026 (#779) : un bloc de 140
  lignes de balisage et 90 de styles, qui ne partage avec la page que les
  listes qu'elle charge (lots, baux actifs) et trois gestes qu'elle porte
  (créer un bail, ouvrir les accès, corriger un locataire).

  Le lot choisi dans les pastilles, sur TOUS ses lots, désigne la colonne du tableau des
  charges et le plan (#4034). D'où leur voisinage, avant les cartes.
-->
<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import {
		bailleur,
		type Bail,
		type LocataireSansBail,
		type MonLot,
		type NiveauATracer,
	} from '#lib/api/index.ts';
	import { bailEnPlace, nomLocataire, parPersonne } from '#lib/bail.ts';
	import ChargementPartiel from '#lib/components/ChargementPartiel.svelte';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import GesteCommente from '#lib/components/GesteCommente.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import PlanDuLot from '#lib/components/plan-lots/PlanDuLot.svelte';
	import DetailReglementLot from '#lib/components/DetailReglementLot.svelte';
	import TableauCharges from '#lib/components/TableauCharges.svelte';
	import { messagePartiel } from '#lib/chargement.ts';
	import { designationDuLot } from '#lib/charges-lots.ts';
	import { fmtDateShort } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { lotSitue, pastillesDeLots } from '#lib/nom-lot.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let lots: MonLot[] = [];
	export let bauxActifs: Bail[] = [];
	/** Non vide = les baux n'ont pas pu être lus (`occupationLue`). */
	export let erreurBaux = '';
	/** Les étages dessinés de ses lots (`plan.mesNiveaux`, #3990). */
	export let niveaux: NiveauATracer[] = [];
	export let erreurPlan = '';
	/** L'adresse de la gestion locative — la page la compose (`routeSousOnglet`). */
	export let routeGestion: string;
	export let onCreerBail: (lotId: number) => void;
	export let onAcces: (bail: Bail) => void;
	export let onModifierLocataire: (bail: Bail) => void;

	let rattaches: LocataireSansBail[] = [];
	let rattachesLus = false;
	let erreurRattaches = '';
	/** Le locataire dont le retrait est ouvert — « lot:compte ». */
	let retire = '';
	async function lireRattaches() {
		try {
			rattaches = await bailleur.locatairesSansBail();
			rattachesLus = true;
			erreurRattaches = '';
		} catch (e) {
			erreurRattaches = messageErreur(e, $t('Impossible de lire les locataires de vos lots'));
			toast('error', erreurRattaches);
		}
	}
	onMount(lireRattaches);

	//  « Vacant » se dit d'un lot dont on a LU les baux et les locataires sans bail (#4067) :
	//  avant, ou si l'une des deux lectures échoue, la carte se tait.
	$: occupationLue = rattachesLus && !erreurBaux;

	$: lotsAvecBail = lots.map((l) => ({
		...l,
		bail: bailEnPlace(bauxActifs, l.id) ?? null,
		//  Rattachés d'après le fichier du syndic, sans bail (#4055) : le lot n'est pas vacant.
		sansBail: rattaches.filter((r) => r.lot_id === l.id),
	}));
	//  Un locataire par carte, ses baux regroupés (`parPersonne`, la clé servie).
	$: locatairesMap = parPersonne(bauxActifs);
	//  Le plan hors de la grille : une carte de lot est trop étroite pour qu'on l'y lise.
	/** En valeur de pastille (`ChoixPastilles` parle en chaînes). */
	let choix = '';
	$: if (lots.length && !lots.some((l) => String(l.id) === choix)) choix = String(lots[0].id);
	$: lotChoisi = lots.find((l) => String(l.id) === choix)?.id ?? null;
	//  Un lot que personne n'a dessiné n'a pas de plan : la carte se tait.
	$: situe = lotChoisi !== null && niveaux.some((n) => n.lots.includes(lotChoisi));
	$: lotsVacants = occupationLue
		? lotsAvecBail.filter((l) => !l.bail && l.sansBail.length === 0)
		: [];
</script>

<ChargementPartiel erreur={messagePartiel(erreurBaux, erreurRattaches)} />
{#if lots.length > 1}
	<ChoixPastilles
		options={pastillesDeLots(lots)}
		bind:valeur={choix}
		tous={false}
		libelle={$t('Lot affiché')}
	/>
{/if}

<!-- Mes charges, lot par lot et au total (#2251, maquette A) -->
<TableauCharges {lotChoisi} />

{#if situe || erreurPlan}
	<div class="card plan-des-lots">
		<PlanDuLot lotId={lotChoisi} {niveaux} erreur={erreurPlan} />
	</div>
{/if}

<!-- Section 1 : Tous les lots possédés -->
<div class="lots-section-label">
	🏢 {$t('Lots possédés ({n})', { n: lots.length })}
</div>
<div class="lots-possedes-grid">
	{#each lotsAvecBail as lot (lot.id)}
		{@const occupe = !!lot.bail || lot.sansBail.length > 0}
		<div
			class="lot-possede-card card"
			class:lot-occupe={occupe}
			class:lot-vacant={!occupe && occupationLue}
		>
			<div class="lpc-header">
				<span class="lbc-lot-badge">{lotSitue(lot.batiment_situation, lot.nom_du_lot)}</span>
				{#if occupe}
					<span class="badge badge-green etat-lot">{$t('Occupé')}</span>
				{:else if occupationLue}
					<span class="badge badge-gray etat-lot">{$t('Vacant')}</span>
				{/if}
			</div>
			<div class="lpc-details">
				{#if lot.etage !== null}<span class="text-muted-sm">{lot.etage_libelle_complet}</span>{/if}
				{#if lot.superficie}<span class="text-muted-sm">
						{$t('{superficie} m²', { superficie: fmtNombre(lot.superficie) })}
					</span>{/if}
			</div>
			<!--  Où est le lot et ce qui le dessert, puis ses alertes (#2215), écrites une fois dans
			      `DetailReglementLot`. -->
			{#if lot.perimetres?.length || (lot.nom_courant && lot.numero_usage)}
				<p class="text-muted-sm designation-lot">{designationDuLot(lot, $t)}</p>
			{/if}
			<DetailReglementLot {lot} />
			{#if lot.bail}
				<div class="lpc-occupant">👤 {nomLocataire(lot.bail, $t)}</div>
			{/if}
			{#each lot.sansBail as r (r.locataire_id)}
				{@const cle = `${r.lot_id}:${r.locataire_id}`}
				<div class="lpc-occupant lpc-sans-bail">
					<span>👤 {$t('{nom} (sans bail)', { nom: r.locataire_nom_affiche })}</span>
					<button
						class="btn btn-xs btn-outline"
						aria-pressed={retire === cle}
						on:click={() => (retire = retire === cle ? '' : cle)}
					>
						{retire === cle ? $t('Annuler') : $t('Retirer')}
					</button>
				</div>
				{#if retire === cle}
					<GesteCommente
						danger
						question={$t('Retirer ce lot à {nom} ? Ses badges vous reviennent tout de suite.')}
						gras={{ nom: r.locataire_nom_affiche }}
						libelle={$t('Retirer')}
						succes={$t('Lot retiré')}
						envoyer={(commentaire) =>
							bailleur.retirerLocataire(r.lot_id, r.locataire_id, commentaire || null)}
						onAnnuler={() => (retire = '')}
						onFait={() => {
							retire = '';
							void lireRattaches();
						}}
					/>
				{/if}
			{/each}
			{#if !lot.bail && !erreurBaux}
				<button class="btn btn-sm btn-primary btn-bail" on:click={() => onCreerBail(lot.id)}>
					{$t('+ Créer un bail')}
				</button>
			{/if}
		</div>
	{/each}
</div>

<!-- Section 2 : Locataires (lots regroupés par locataire) -->
{#if locatairesMap.length > 0}
	<div class="lots-section-label label-suivant">
		👥 {$t('Locataires ({n})', { n: locatairesMap.length })}
	</div>
	{#each locatairesMap as loc (loc.cle)}
		{@const premierBail = loc.bail}
		<div class="locataire-card card">
			<div class="loc-header">
				<div class="loc-name">
					👤 <strong>{nomLocataire(premierBail, $t)}</strong>
					<BadgeStatutBail statut={premierBail.statut} compact />
				</div>
				<div class="loc-contact">
					{#if premierBail.locataire_email}<a
							href="mailto:{premierBail.locataire_email}"
							class="courriel-locataire"
						>
							📬 {premierBail.locataire_email}
						</a>{/if}
					{#if premierBail.locataire_telephone}<span class="text-muted-md">
							📞 {premierBail.locataire_telephone}
						</span>{/if}
				</div>
			</div>
			<div class="loc-lots">
				{#each loc.baux as bail (bail.id)}
					{@const lot = lots.find((l) => l.id === bail.lot_id)}
					{#if lot}
						<div class="loc-lot-row">
							<span class="lbc-lot-badge">{lotSitue(lot.batiment_situation, lot.nom_du_lot)}</span>
							<span class="text-muted-sm">
								{bail.date_entree_connue === false
									? `${$t('Entrée :')} ${$t('non renseignée')}`
									: $t('Depuis le {date}', {
											date: fmtDateShort(bail.date_entree),
										})}{bail.date_sortie_prevue
									? `${SEPARATEUR.point}${$t('Sortie prévue {date}', { date: fmtDateShort(bail.date_sortie_prevue) })}`
									: ''}
							</span>
						</div>
					{/if}
				{/each}
			</div>
			<div class="lbc-actions">
				<button class="btn btn-sm btn-outline" on:click={() => goto(routeGestion)}>
					📋 {$t('Gestion locative')}
				</button>
				<button class="btn btn-sm btn-outline" on:click={() => onAcces(premierBail)}>
					🔑 {$t('Accès')}
				</button>
				<button
					class="btn-icon-edit"
					aria-label={$t('Modifier le locataire')}
					title={$t('Modifier')}
					on:click={() => onModifierLocataire(premierBail)}
				>
					&#x270F;&#xFE0F;
				</button>
			</div>
		</div>
	{/each}
{/if}

<!-- Lots vacants (rappel rapide) -->
{#if lotsVacants.length > 0}
	<div class="lots-section-label label-suivant">
		🔓 {$t('Lots vacants ({n})', { n: lotsVacants.length })}
	</div>
	<p class="note-vacants">
		<PhraseBalisee
			phrase={$t(
				"Ces lots n'ont pas de bail actif. Créez un bail depuis la fiche du lot ci-dessus ou l'onglet {onglet}.",
			)}
			gras={{ onglet: $t('Gestion locative') }}
		/>
	</p>
{/if}

<style>
	.designation-lot {
		margin: 0.5rem 0 0;
	}
	.lbc-actions {
		display: flex;
		gap: 0.4rem;
		flex-wrap: wrap;
		margin-top: 0.3rem;
	}
	/* Lots possédés grid */
	.lots-possedes-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(220px, 100%), 1fr));
		gap: 0.6rem;
		margin-bottom: 0.6rem;
	}
	.plan-des-lots {
		max-width: 44rem;
		margin-bottom: 0.6rem;
	}
	.lot-possede-card {
		padding: 0.85rem 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}
	.lot-possede-card.lot-occupe {
		border-left: 3px solid var(--color-success);
	}
	/*  Un lot vacant se retire par son FOND et ses tirets, jamais par l'opacité (#4036) :
	    à 0,8, « Vacant » tombait à 3,4:1 au clair et 4,0 au sombre. Même parti que la
	    carte archivée (`.carte-liste.attenue`). */
	.lot-possede-card.lot-vacant {
		border-style: dashed;
		border-left-width: 3px;
		background: var(--color-neutre-fond);
		box-shadow: none;
	}
	.lpc-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.4rem;
	}
	.lpc-details {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		align-items: center;
	}
	.lpc-occupant {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
	}

	.lpc-sans-bail {
		display: flex;
		align-items: center;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0.4rem;
	}

	/* Locataire cards */
	.locataire-card {
		padding: 1rem 1.2rem;
		margin-bottom: 0.6rem;
	}
	.loc-header {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		margin-bottom: 0.6rem;
	}
	.loc-name {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
		font-size: var(--fs-lg);
	}
	.loc-contact {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
		align-items: center;
	}
	.loc-lots {
		border-top: 1px solid var(--color-border);
		padding-top: 0.5rem;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		margin-bottom: 0.5rem;
	}
	.loc-lot-row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
		padding: 0.3rem 0.5rem;
		background: var(--color-neutre-fond);
		border-radius: var(--radius);
	}
	.etat-lot {
		font-size: var(--fs-2xs);
	}
	.btn-bail {
		margin-top: 0.4rem;
	}
	.label-suivant {
		margin-top: 1.8rem;
	}
	.courriel-locataire {
		color: var(--color-primary);
		font-size: var(--fs-md);
	}
	.note-vacants {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		margin: 0 0 0.6rem;
	}
</style>

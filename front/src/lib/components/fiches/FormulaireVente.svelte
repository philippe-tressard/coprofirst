<!--
  **Enregistrer une vente** (#4129), depuis la fiche d'un lot : les lots, la date, qui vend, qui
  achète. Le récapitulatif se calcule au serveur à chaque réponse (`POST /admin/ventes/apercu`),
  et les questions qu'il pose — ce que devient un vendeur sans lot, qui reprend le bail, un badge
  rendu ou non — n'apparaissent que quand elles se posent. « Enregistrer » reste fermé tant
  qu'il en manque une, ou que l'aperçu affiché n'est plus celui de la saisie.
-->
<script lang="ts" context="module">
	let compteur = 0;
</script>

<script lang="ts">
	import { createEventDispatcher, onDestroy, onMount } from 'svelte';
	import {
		ApiError,
		ventes,
		type ApercuVente,
		type LotAVendre,
		type SaisieVente,
	} from '#lib/api/index.ts';
	import CadreFormulaire from '#lib/components/CadreFormulaire.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import SectionFormulaire from '#lib/components/SectionFormulaire.svelte';
	import { jourIso } from '#lib/date.ts';
	import { dernierAppel } from '#lib/dernier-appel.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { basculerDans } from '#lib/utils.ts';
	import {
		acheteurVide,
		cleBadge,
		estRempli,
		nomDe,
		saisieDe,
		vendeursPossibles,
		type AcheteurEnSaisie,
	} from '#lib/vente.ts';
	import AcheteursVente from './AcheteursVente.svelte';
	import AchatDeclare from './AchatDeclare.svelte';
	import RecapitulatifVente from './RecapitulatifVente.svelte';

	export let lotId: number;
	/** Le compte qui dit avoir acheté ce lot (#4130) : ses réponses préremplissent la saisie. */
	export let acheteurId: number | null = null;

	const dispatch = createEventDispatcher<{ annuler: void; enregistree: void }>();
	const uid = `vente-${++compteur}`;
	const dernier = dernierAppel();
	onDestroy(dernier.annuler);

	let lots: LotAVendre[] = [];
	let chargement = true;
	let erreurLots = '';

	let lotIds = new Set([lotId]);
	let dateVente = jourIso();
	/** Ceux dont la case n'est plus à son défaut : tous vendent, sauf qui gère ou aide pour un autre. */
	let inverses = new Set<number>();
	let acheteurs: AcheteurEnSaisie[] = [acheteurVide(0)];
	let bailleur: number | null = null;
	let devenirs: Record<number, string> = {};
	/** « oui » : rendu ou à récupérer ; « non » : il le garde. */
	let badges: Record<string, string> = {};
	/** Par lien au lot. « oui » : il gérait ou aidait pour le vendeur. */
	let acces: Record<number, string> = {};

	let apercu: ApercuVente | null = null;
	/** La saisie que l'aperçu affiché décrit. */
	let decrite = '';
	let erreurApercu = '';
	let enCours = false;

	onMount(async () => {
		try {
			lots = await ventes.lots(lotId);
		} catch (e) {
			erreurLots = messageErreur(e, $t('Chargement impossible'));
		} finally {
			chargement = false;
		}
	});

	$: possibles = vendeursPossibles(lots, lotIds);
	$: vendeurIds = possibles
		.filter((v) => v.pour_autrui === inverses.has(v.compte_id))
		.map((v) => v.compte_id);
	$: saisie = chargement
		? null
		: saisieDe({ lotIds, dateVente, vendeurIds, acheteurs, bailleur, devenirs, badges, acces });
	$: cle = saisie ? JSON.stringify(saisie) : '';
	$: demander(cle);

	function demander(voulue: string) {
		erreurApercu = '';
		if (!voulue) {
			dernier.annuler();
			apercu = null;
			return;
		}
		dernier.lancer(
			() => ventes.apercu(JSON.parse(voulue) as SaisieVente),
			(recu) => {
				for (const v of recu.vendeurs) devenirs[v.compte_id] ||= v.devenir;
				apercu = recu;
				decrite = voulue;
			},
			(e) => {
				apercu = null;
				erreurApercu = messageErreur(e, $t('Récapitulatif indisponible'));
			},
		);
	}

	//  Ce que devient un vendeur dépend des lots et des vendeurs : la réponse d'avant ne vaut plus.
	function basculer(ensemble: Set<number>, id: number) {
		devenirs = {};
		acces = {};
		return basculerDans(ensemble, id);
	}

	$: optionsDevenir = [
		{ val: 'parti', label: $t('Il part') },
		{ val: 'locataire', label: $t('Il reste, comme locataire') },
		{ val: 'garde', label: $t('Garder son compte tel quel') },
	];
	$: optionsRendu = [
		{ val: 'oui', label: $t('Rendu, ou à récupérer') },
		{ val: 'non', label: $t('Il le garde') },
	];

	$: optionsAcces = [
		{ val: 'oui', label: $t('Oui, pour le vendeur') },
		{ val: 'non', label: $t('Non, il le garde') },
	];

	async function enregistrer() {
		if (!saisie || !apercu?.pret || cle !== decrite) return;
		const { empreinte } = apercu;
		const envoyee = saisie;
		enCours = true;
		const fait = await tenter(async () => {
			try {
				await ventes.enregistrer(envoyee, empreinte);
			} catch (e) {
				//  Le lot a changé entre-temps : le récapitulatif se relit avant de recommencer.
				if (e instanceof ApiError && e.status === 409) demander(cle);
				throw e;
			}
		}, $t('Vente enregistrée'));
		enCours = false;
		if (fait) dispatch('enregistree');
	}
</script>

<div class="vente">
	<CadreFormulaire titre={$t('Enregistrer une vente')} on:fermer={() => dispatch('annuler')}>
		<EtatListe {chargement} erreur={erreurLots} vide={false}>
			{#if acheteurId}
				<AchatDeclare compteId={acheteurId} bind:acheteurs bind:dateVente />
			{/if}
			<SectionFormulaire titre={$t('Lots vendus')} idTitre="{uid}-lots" premiere>
				<div class="cases" role="group" aria-labelledby="{uid}-lots">
					{#each lots as lot (lot.id)}
						<label class="case">
							<input
								type="checkbox"
								checked={lotIds.has(lot.id)}
								on:change={() => (lotIds = basculer(lotIds, lot.id))}
							/>
							{lot.nom_du_lot}
						</label>
					{/each}
				</div>
				<div class="field">
					<label for="{uid}-date">
						{$t('Date de la vente')}<EtoileRequis vide={!dateVente} />
					</label>
					<input id="{uid}-date" type="date" max={jourIso()} bind:value={dateVente} />
				</div>
			</SectionFormulaire>

			<SectionFormulaire titre={$t('Vendeur')} idTitre="{uid}-vendeurs">
				{#if possibles.length}
					<div class="cases" role="group" aria-labelledby="{uid}-vendeurs">
						{#each possibles as v (v.compte_id)}
							<label class="case">
								<input
									type="checkbox"
									checked={vendeurIds.includes(v.compte_id)}
									on:change={() => (inverses = basculer(inverses, v.compte_id))}
								/>
								{v.nom}
							</label>
						{/each}
					</div>
				{:else}
					<p class="muted">{$t('Aucun copropriétaire inscrit sur ce lot.')}</p>
				{/if}
				{#each apercu?.vendeurs.filter((v) => v.sans_lot) ?? [] as v (v.compte_id)}
					<div class="question">
						<ChoixPastilles
							options={optionsDevenir}
							bind:valeur={devenirs[v.compte_id]}
							tous={false}
							radio="{uid}-devenir-{v.compte_id}"
							libelle={$t('{nom} n’a plus de lot après cette vente', { nom: v.nom })}
							libelleVisible
							defilante={false}
						/>
					</div>
				{/each}
				{#each apercu?.acces_a_dire ?? [] as a (a.lien_id)}
					<div class="question">
						<ChoixPastilles
							options={optionsAcces}
							bind:valeur={acces[a.lien_id]}
							tous={false}
							radio="{uid}-acces-{a.lien_id}"
							libelle={$t('{nom} a aussi accès à : {lot}. Est-ce pour le vendeur ?', {
								nom: a.nom,
								lot: a.lot,
							})}
							libelleVisible
							requis
							defilante={false}
						/>
					</div>
				{/each}
				{#each apercu?.badges_ailleurs ?? [] as b (cleBadge(b))}
					<div class="question">
						<ChoixPastilles
							options={optionsRendu}
							bind:valeur={badges[cleBadge(b)]}
							tous={false}
							radio="{uid}-badge-{cleBadge(b)}"
							libelle={$t('{badge}, en main de {nom}, n’est pas un badge des lots vendus', {
								badge: b.libelle,
								nom: b.vendeur,
							})}
							libelleVisible
							requis
							defilante={false}
						/>
					</div>
				{/each}
			</SectionFormulaire>

			<SectionFormulaire titre={$t('Acheteur')} requis rempli={acheteurs.some(estRempli)}>
				<AcheteursVente {uid} bind:acheteurs />
				{#if apercu?.demander_bailleur}
					<label class="field">
						{$t('Qui reprend le bail en cours ?')}
						<select bind:value={bailleur}>
							<option value={null}>{$t('À préciser plus tard')}</option>
							{#each acheteurs.filter(estRempli) as a (a.cle)}
								<option value={a.cle}>{nomDe(a)}</option>
							{/each}
						</select>
					</label>
				{/if}
			</SectionFormulaire>

			<SectionFormulaire titre={$t('Récapitulatif')}>
				<div aria-busy={!!cle && cle !== decrite}>
					{#if erreurApercu}
						<div class="alert alert-error" role="alert">{erreurApercu}</div>
					{:else if apercu}
						<RecapitulatifVente {apercu} />
						{#if !apercu.pret && !apercu.blocages.length}
							<p class="muted attente">{$t('Il reste à répondre aux questions sur le vendeur.')}</p>
						{/if}
					{:else}
						<p class="muted">{$t('Il s’affiche dès qu’un acheteur est renseigné.')}</p>
					{/if}
				</div>
			</SectionFormulaire>

			<PiedFormulaire
				{enCours}
				desactive={!apercu?.pret || cle !== decrite}
				soumission={false}
				on:annule={() => dispatch('annuler')}
				on:enregistre={enregistrer}
			/>
		</EtatListe>
	</CadreFormulaire>
</div>

<style>
	.vente,
	.question,
	.attente {
		margin-top: 0.75rem;
	}
	/*  Au doigt, deux cases voisines ne se confondent pas. */
	.cases {
		display: grid;
		gap: 0.6rem;
		margin-bottom: 0.75rem;
	}
</style>

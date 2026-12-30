<!--
  « Nouvelle demande d'accès » d'un résident (#4370) : quoi, pour quel lot, combien, pourquoi.
  Avant d'envoyer, il lit ce que le syndic facturera et à qui — son bailleur, s'il est locataire.
-->
<script lang="ts">
	import {
		mesDemandesAcces,
		type ConditionsDemande,
		type MonLot,
		type RaisonDemande,
	} from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import {
		COMMENTAIRE_DEMANDE_MAX,
		phraseFacturation,
		RAISONS_DEMANDE,
	} from '#lib/demandes-acces.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lotSitue } from '#lib/nom-lot.ts';
	import { TYPES_ACCES } from '#lib/types-acces.ts';

	export let ouvert = false;
	export let mesLots: MonLot[] = [];
	export let onEnvoyee: () => void;

	let lotId: number | null = null;
	let type = 'vigik';
	let quantite: number | null = 1;
	let raison = '';
	let commentaire = '';
	let enCours = false;
	let conditions: ConditionsDemande | null = null;

	//  Un seul lot : le choisir n'apprend rien à personne.
	$: if (ouvert && lotId === null && mesLots.length === 1) lotId = mesLots[0].id;
	$: void lireConditions(lotId);

	let demande: number | null = null;
	/** Sans elles, l'envoi reste possible : l'encart se tait, il n'annonce pas « gratuit ». */
	async function lireConditions(id: number | null) {
		demande = id;
		conditions = null;
		if (!id) return;
		try {
			const lues = await mesDemandesAcces.conditions(id);
			if (demande === id) conditions = lues; // on a pu changer de lot entre-temps
		} catch {
			if (demande === id) conditions = null;
		}
	}

	$: annonce = conditions && phraseFacturation(conditions, type, quantite ?? 1, $t);
	$: incomplet = !lotId || !raison || !quantite;

	async function envoyer() {
		if (!lotId || !quantite || !raison) return;
		const corps = {
			lot_id: lotId,
			type,
			quantite,
			raison: raison as RaisonDemande,
			motif: commentaire.trim() || null,
		};
		enCours = true;
		await tenter(async () => {
			await mesDemandesAcces.creer(corps);
			ouvert = false;
			raison = '';
			commentaire = '';
			quantite = 1;
			onEnvoyee();
		}, $t('Demande envoyée au conseil syndical'));
		enCours = false;
	}
</script>

{#if ouvert}
	<FormulaireCreation titre={$t("Nouvelle demande d'accès")}>
		<form on:submit|preventDefault={envoyer}>
			<div class="form-grid">
				<ChoixPastilles
					options={TYPES_ACCES.map((o) => ({ ...o, label: $t(o.label) }))}
					bind:valeur={type}
					tous={false}
					libelle={$t("Type d'accès")}
					libelleVisible
					requis
					radio="commande-type"
					defilante={false}
				/>
				<label class="field">
					<span>{$t('Lot concerné')}<EtoileRequis vide={!lotId} /></span>
					<select bind:value={lotId} required>
						<option value={null}>{$t('— Sélectionner —')}</option>
						{#each mesLots as lot (lot.id)}
							<option value={lot.id}>{lotSitue(lot.batiment_situation, lot.nom_du_lot)}</option>
						{/each}
					</select>
				</label>
				<label class="field">
					<span>{$t('Quantité')}<EtoileRequis vide={!quantite} /></span>
					<input type="number" bind:value={quantite} min="1" max="5" />
				</label>
				<ChoixPastilles
					options={RAISONS_DEMANDE.map((o) => ({ ...o, label: $t(o.label) }))}
					bind:valeur={raison}
					tous={false}
					libelle={$t('Motif')}
					libelleVisible
					requis
					radio="commande-raison"
					defilante={false}
				/>
				<label class="field champ-large">
					{$t('Commentaire')}
					<textarea
						bind:value={commentaire}
						rows="2"
						maxlength={COMMENTAIRE_DEMANDE_MAX}
						placeholder={$t('Une précision, vos heures de présence…')}></textarea>
					<span class="aide">{$t('Lu par vous et par le conseil syndical.')}</span>
				</label>
			</div>
			{#if annonce}
				<div class="facturation">
					<EncartAvertissement role="status">
						<strong>{annonce.titre}</strong>
						{annonce.suite}
					</EncartAvertissement>
				</div>
			{/if}
			<PiedFormulaire {enCours} desactive={incomplet} on:annule={() => (ouvert = false)} />
		</form>
	</FormulaireCreation>
{/if}

<style>
	.facturation {
		margin-top: 0.8rem;
	}
</style>

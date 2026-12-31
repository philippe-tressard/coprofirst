<!--
  « Nouvelle demande d'accès » d'un résident (#4370) : quoi, pour quel lot, combien, pourquoi.
  Avant d'envoyer, il lit ce que le syndic facturera et à qui — son bailleur, s'il est locataire.
-->
<script lang="ts">
	import { mesDemandesAcces, type ConditionsDemande, type MonLot } from '#lib/api/index.ts';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { corpsDemande, phraseFacturation, saisieVide } from '#lib/demandes-acces.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import ChampsDemandeAcces from './ChampsDemandeAcces.svelte';

	export let ouvert = false;
	export let mesLots: MonLot[] = [];
	export let onEnvoyee: () => void;

	let saisie = saisieVide();
	let enCours = false;
	let conditions: ConditionsDemande | null = null;

	$: void lireConditions(saisie.lotId);

	let demande: number | null = null;
	/** Sans elles, l'envoi reste possible : l'encart se tait, il n'annonce pas « gratuit ». */
	async function lireConditions(id: number | null) {
		if (id === demande) return;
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

	$: annonce = conditions && phraseFacturation(conditions, saisie.type, saisie.quantite ?? 1, $t);
	$: corps = corpsDemande(saisie);

	async function envoyer() {
		if (!corps) return;
		const partie = { ...corps, motif: saisie.commentaire.trim() || null };
		enCours = true;
		await tenter(async () => {
			await mesDemandesAcces.creer(partie);
			ouvert = false;
			saisie = { ...saisieVide(), type: saisie.type, lotId: saisie.lotId };
			onEnvoyee();
		}, $t('Demande envoyée au conseil syndical'));
		enCours = false;
	}
</script>

{#if ouvert}
	<FormulaireCreation titre={$t("Nouvelle demande d'accès")}>
		<form on:submit|preventDefault={envoyer}>
			<ChampsDemandeAcces
				bind:saisie
				lots={mesLots}
				{annonce}
				commentaire={{
					libelle: $t('Commentaire'),
					aide: $t('Lu par vous et par le conseil syndical.'),
					exemple: $t('Une précision, vos heures de présence…'),
				}}
			/>
			<PiedFormulaire {enCours} desactive={!corps} on:annule={() => (ouvert = false)} />
		</form>
	</FormulaireCreation>
{/if}

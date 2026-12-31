<!--
  Le conseil saisit une demande au nom d'un résident (#4370) : reçue de vive voix ou par
  courriel, elle suit alors le même parcours, courriels et facturation compris.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import {
		demandesAcces,
		type Demandeur,
		type DemandeDetail,
		type LigneRecherche,
	} from '#lib/api/index.ts';
	import CompteRetenu from '#lib/components/CompteRetenu.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import LibelleGroupe from '#lib/components/LibelleGroupe.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import ChoixCompte from '#lib/components/fiches/ChoixCompte.svelte';
	import { corpsDemande, phraseFacturationConseil, saisieVide } from '#lib/demandes-acces.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { comptesDuSite } from '#lib/vente.ts';
	import ChampsDemandeAcces from './ChampsDemandeAcces.svelte';

	export let onSaisie: (demande: DemandeDetail) => void;
	export let onAnnuler: () => void;

	let comptes: LigneRecherche[] = [];
	let compte: LigneRecherche | null = null;
	let demandeur: Demandeur | null = null;
	let erreur = '';
	let saisie = saisieVide();
	let enCours = false;

	onMount(async () => {
		try {
			comptes = (await comptesDuSite()).filter((c) => c.compte_ouvert);
		} catch (e) {
			erreur = messageErreur(e, $t('Les comptes n’ont pas pu être lus.'));
		}
	});

	async function choisir(choisi: LigneRecherche | null) {
		compte = choisi;
		demandeur = null;
		erreur = '';
		saisie.lotId = null;
		if (!choisi) return;
		try {
			const lu = await demandesAcces.demandeur(choisi.id);
			if (compte === choisi) demandeur = lu; // on a pu changer de personne entre-temps
		} catch (e) {
			if (compte === choisi) erreur = messageErreur(e, $t('Ses lots n’ont pas pu être lus.'));
		}
	}

	$: lot = demandeur?.lots.find((l) => l.id === saisie.lotId) ?? null;
	$: annonce =
		demandeur && lot
			? phraseFacturationConseil(
					{ prix: demandeur.prix, facture_au_bailleur: lot.facture_au_bailleur },
					saisie.type,
					saisie.quantite ?? 1,
					$t,
				)
			: null;
	$: corps = corpsDemande(saisie);

	async function enregistrer() {
		if (!compte || !corps) return;
		const demande = {
			...corps,
			user_id: compte.id,
			commentaire_cs: saisie.commentaire.trim() || null,
		};
		enCours = true;
		await tenter(
			async () => onSaisie(await demandesAcces.saisir(demande)),
			$t('Demande enregistrée'),
		);
		enCours = false;
	}
</script>

<FormulaireCreation titre={$t('Saisir une demande pour un résident')}>
	<form on:submit|preventDefault={enregistrer}>
		<div class="demandeur">
			<LibelleGroupe titre={$t('Demandeur')} requis vide={!compte} id="saisie-demandeur">
				{#if compte}
					<CompteRetenu
						nom={compte.titre}
						detail={compte.sous_titre}
						titreChanger={$t('Changer de demandeur')}
						on:changer={() => choisir(null)}
					/>
				{:else}
					<ChoixCompte
						id="saisie-demandeur-compte"
						{comptes}
						on:choisir={(e) => choisir(e.detail)}
					/>
				{/if}
			</LibelleGroupe>
			<EtatListe compact {erreur} />
			<span class="aide">
				{#if demandeur && !demandeur.lots.length}
					{$t('Ce compte n’est rattaché à aucun lot : la demande ne peut pas être enregistrée.')}
				{:else}
					{$t(
						'Le demandeur sera prévenu. S’il n’a pas de compte, affectez-lui un badge du stock avec le crayon de la liste.',
					)}
				{/if}
			</span>
		</div>
		{#if demandeur?.lots.length}
			<ChampsDemandeAcces
				bind:saisie
				lots={demandeur.lots}
				{annonce}
				commentaire={{
					libelle: $t('Commentaire du conseil'),
					aide: $t('Lu par le conseil syndical seul.'),
				}}
			/>
		{/if}
		<PiedFormulaire {enCours} desactive={!demandeur?.lots.length || !corps} on:annule={onAnnuler} />
	</form>
</FormulaireCreation>

<style>
	.demandeur {
		margin-bottom: 0.9rem;
	}
</style>

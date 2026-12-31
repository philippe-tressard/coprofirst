<!--
  Les champs d'une demande de badge (#4370) : quoi, pour quel lot, combien, pourquoi. Les mêmes
  pour le résident qui la fait et pour le conseil qui la saisit en son nom ; seul le commentaire
  change de lecteurs.
-->
<script lang="ts">
	import type { MonLot } from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import {
		COMMENTAIRE_DEMANDE_MAX,
		RAISONS_DEMANDE,
		type AnnonceFacturation,
		type SaisieDemande,
	} from '#lib/demandes-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lotSitue } from '#lib/nom-lot.ts';
	import { TYPES_ACCES } from '#lib/types-acces.ts';

	export let saisie: SaisieDemande;
	export let lots: Pick<MonLot, 'id' | 'batiment_situation' | 'nom_du_lot'>[];
	/** Ce que le syndic facturera, et à qui : lu avant d'envoyer. */
	export let annonce: AnnonceFacturation | null = null;
	export let commentaire: { libelle: string; aide: string; exemple?: string };

	//  Un seul lot : le choisir n'apprend rien à personne.
	$: if (saisie.lotId === null && lots.length === 1) saisie.lotId = lots[0].id;
</script>

<div class="form-grid">
	<ChoixPastilles
		options={TYPES_ACCES.map((o) => ({ ...o, label: $t(o.label) }))}
		bind:valeur={saisie.type}
		tous={false}
		libelle={$t("Type d'accès")}
		libelleVisible
		requis
		radio="commande-type"
		defilante={false}
	/>
	<label class="field">
		<span>{$t('Lot concerné')}<EtoileRequis vide={!saisie.lotId} /></span>
		<select bind:value={saisie.lotId} required>
			<option value={null}>{$t('— Sélectionner —')}</option>
			{#each lots as lot (lot.id)}
				<option value={lot.id}>{lotSitue(lot.batiment_situation, lot.nom_du_lot)}</option>
			{/each}
		</select>
	</label>
	<label class="field">
		<span>{$t('Quantité')}<EtoileRequis vide={!saisie.quantite} /></span>
		<input type="number" bind:value={saisie.quantite} min="1" max="5" />
	</label>
	<ChoixPastilles
		options={RAISONS_DEMANDE.map((o) => ({ ...o, label: $t(o.label) }))}
		bind:valeur={saisie.raison}
		tous={false}
		libelle={$t('Motif')}
		libelleVisible
		requis
		radio="commande-raison"
		defilante={false}
	/>
	<label class="field champ-large">
		{commentaire.libelle}
		<textarea
			bind:value={saisie.commentaire}
			rows="2"
			maxlength={COMMENTAIRE_DEMANDE_MAX}
			placeholder={commentaire.exemple}></textarea>
		<span class="aide">{commentaire.aide}</span>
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

<style>
	.facturation {
		margin-top: 0.8rem;
	}
</style>

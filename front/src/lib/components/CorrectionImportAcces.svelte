<!--
  La correction d'une ligne de l'import des badges (Vigik, télécommandes) : son lot, sa
  possession, une note — ouverte sous la ligne corrigée.

  Le badge a pu changer de main depuis l'ouverture : `enregistre` ne porte que ce que le
  formulaire a CHANGÉ, jamais toute la ligne. L'onglet garde l'appel réseau.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import type { LotPourBadge, UtilisateurAdmin } from '#lib/api/index.ts';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { t } from '#lib/i18n/index.ts';
	import {
		changements,
		libelleLotPourBadge,
		type LigneImport,
		type ModeleImportAcces,
	} from '#lib/imports-acces.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { champDe, nombreOuNull } from '#lib/utils.ts';

	export let imp: LigneImport;
	export let modele: ModeleImportAcces;
	export let lots: LotPourBadge[] = [];
	/** Les comptes, pour désigner le locataire qui a le badge en main. */
	export let comptes: UtilisateurAdmin[] = [];
	export let enCours = false;

	const dispatch = createEventDispatcher<{ enregistre: Record<string, unknown> }>();

	let lot = String(imp.lot_id ?? '');
	let chezLocataire = imp.chez_locataire;
	let locataire = String(imp.user_locataire_id ?? '');
	let notes = imp.notes_admin ?? '';
	//  Les cases propres à un type (« Locataire a refusé ») : le modèle les déclare.
	let booleens: Record<string, boolean> = Object.fromEntries(
		modele.champsBooleens.map((c) => [c.cle, champDe(imp, c.cle) === true]),
	);

	const saisie = (): Record<string, unknown> => ({
		//  `null` DÉLIE : le serveur distingue un champ absent d'un champ vidé (#1194).
		lot_id: nombreOuNull(lot),
		chez_locataire: chezLocataire,
		//  Le locataire qui l'a en main : il en devient porteur (#1194).
		user_locataire_id: chezLocataire ? nombreOuNull(locataire) : null,
		notes_admin: notes,
		...booleens,
	});
	const ouverte = saisie();
	function enregistrer() {
		const voulue = saisie();
		const change = changements(ouverte, voulue);
		//  La remise et son locataire se disent ensemble : « sans compte » est une réponse, et la
		//  ligne peut nommer un locataire à qui le badge n'est pas remis.
		if ('chez_locataire' in change) change.user_locataire_id = voulue.user_locataire_id;
		dispatch('enregistre', change);
	}
</script>

<div class="imp-edit-form card form-correction">
	<p class="aide">
		<PhraseBalisee
			phrase={$t('Indices du fichier : {proprietaire}')}
			gras={{ proprietaire: imp.nom_proprietaire || '—' }}
		/>{imp.nom_locataire
			? `${SEPARATEUR.point}${$t('locataire {nom}', { nom: imp.nom_locataire })}`
			: ''}{SEPARATEUR.point}{$t(modele.colonneCle.entete).toLowerCase()}
		<code>{champDe(imp, modele.colonneCle.cle) ?? '—'}</code>
	</p>
	<div class="imp-edit-grid">
		<div class="field champ-large">
			<label for="imp-lot">{$t('Lot')}<EtoileRequis vide={!lot} /></label>
			<select id="imp-lot" bind:value={lot}>
				<option value="">{$t('— Aucun lot (délier) —')}</option>
				<!--  Le copropriétaire est celui du FICHIER DES LOTS : c'est le
			      seul nom qu'un lot sans compte possède (#1154, #1194). -->
				{#each lots as l (l.id)}
					<option value={String(l.id)}>{libelleLotPourBadge(l)}</option>
				{/each}
			</select>
		</div>
		<div class="field imp-field-checkbox">
			<label>
				<input type="checkbox" bind:checked={chezLocataire} />
				{$t('Remis au locataire')}
			</label>
			<p class="aide sous-case">
				{$t('Sinon, il est chez les copropriétaires du lot.')}
			</p>
		</div>
		{#if chezLocataire}
			<!--  Retour du 23/09/2026 : « on ne peut pas rattacher le
		      locataire ». Son compte, s'il en a un, le rend porteur. -->
			<div class="field">
				<label for="imp-locataire">{$t('Locataire')}</label>
				<select id="imp-locataire" bind:value={locataire}>
					<option value="">{$t('— sans compte —')}</option>
					{#each comptes as u (u.id)}
						<option value={String(u.id)}>{u.nom_affiche}</option>
					{/each}
				</select>
			</div>
		{/if}
		{#each modele.champsBooleens as c (c.cle)}
			<div class="field imp-field-checkbox">
				<label>
					<input type="checkbox" bind:checked={booleens[c.cle]} />
					{$t(c.libelle)}
				</label>
			</div>
		{/each}
		<div class="field champ-large">
			<label for="imp-notes">{$t('Notes admin')}</label>
			<input id="imp-notes" type="text" bind:value={notes} placeholder={$t('Note interne…')} />
		</div>
	</div>
	<PiedFormulaire {enCours} soumission={false} on:annule on:enregistre={enregistrer} />
</div>

<style>
	.form-correction {
		margin: 0.5rem 0;
	}
</style>

<!--
  La correction d'une ligne de l'import des lots (Admin › Import des lots) :
  le lot en base, ses occupants, une note — ouverte sous la ligne corrigée.

  Extrait d'`OngletImportLots` le 08/10/2026 (#1571) : l'onglet frôlait les
  500 lignes, et ses styles en ligne ne pouvaient passer en classes sans le faire
  déborder. Le formulaire porte sa saisie (`bind:`) ; l'onglet garde l'appel
  réseau, qu'il lance sur `enregistre`.
-->
<script lang="ts">
	import IconeAction from '#lib/components/IconeAction.svelte';
	import type { LigneImportLot, MonLot, UtilisateurAdmin } from '#lib/api/index.ts';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { TYPES_LIEN } from '#lib/liens-lot.ts';
	import { lotSitue } from '#lib/nom-lot.ts';
	import { t } from '#lib/i18n/index.ts';

	export let imp: LigneImportLot;
	export let lots: MonLot[] = [];
	export let utilisateurs: UtilisateurAdmin[] = [];
	export let enCours = false;
	/** Le lot choisi, en chaîne — vide : non lié. */
	export let lot = '';
	/** `avant` : le compte que la ligne nommait déjà — absent d'une rangée ajoutée ici. */
	export let occupants: { user_id: string; type_lien: string; avant?: string }[] = [];
	export let notes = '';

	function ajouterOccupant() {
		occupants = [...occupants, { user_id: '', type_lien: 'locataire' }];
	}

	function supprimerOccupant(i: number) {
		occupants = occupants.filter((_, idx) => idx !== i);
	}
</script>

<div class="imp-edit-form card correction">
	<h3 class="titre-correction">
		<PhraseBalisee
			phrase={$t('Lier : {lot}')}
			italique={{
				lot: `${imp.nom_coproprietaire ?? '—'}${SEPARATEUR.tiret}${$t(
					'Bât. {batiment} n°{numero}',
					{
						batiment: imp.batiment_nom ?? imp.batiment_id ?? '',
						numero: imp.numero,
					},
				)} (${imp.type_raw})`,
			}}
		/>
	</h3>
	<!-- Lot en base -->
	<div class="field champ-lot">
		<label for="imp-lot-{imp.id}">{$t('Lot en base')}</label>
		<select id="imp-lot-{imp.id}" bind:value={lot}>
			<option value="">{$t('— Non lié —')}</option>
			{#each lots as l (l.id)}
				<option value={String(l.id)}>
					{lotSitue(l.batiment_situation, l.nom_du_lot)}
				</option>
			{/each}
		</select>
	</div>
	<!-- Occupants -->
	<div class="occupants-editor">
		<div class="occupants-header">
			<span class="titre-occupants">{$t('Occupants du lot')}</span>
			<button type="button" class="btn btn-sm btn-outline" on:click={ajouterOccupant}>
				+ {$t('Ajouter')}
			</button>
		</div>
		{#each occupants as occ, i (occ)}
			<div class="occupant-row">
				<select bind:value={occ.type_lien} class="select-role">
					{#each TYPES_LIEN as tl (tl.value)}
						<option value={tl.value}>{$t(tl.libelle)}</option>
					{/each}
				</select>
				<select bind:value={occ.user_id} class="select-user">
					<option value="">{$t('— Non lié —')}</option>
					{#each utilisateurs as u (u.id)}
						<option value={String(u.id)}>{u.nom_affiche} ({u.email})</option>
					{/each}
				</select>
				<button
					type="button"
					class="btn-icon-danger"
					aria-label={$t('Retirer cet occupant')}
					title={$t('Retirer')}
					on:click={() => supprimerOccupant(i)}
				>
					<IconeAction icone="trash-2" />
				</button>
			</div>
		{/each}
	</div>
	<!-- Notes -->
	<div class="field champ-notes">
		<label for="imp-notes-{imp.id}">{$t('Notes admin')}</label>
		<input
			id="imp-notes-{imp.id}"
			type="text"
			bind:value={notes}
			placeholder={$t('Note interne…')}
		/>
	</div>
	<PiedFormulaire {enCours} soumission={false} on:annule on:enregistre />
</div>

<style>
	.correction {
		margin: 0.5rem 0;
	}
	.titre-correction {
		font-size: var(--fs-base);
		font-weight: 700;
		margin-bottom: 0.75rem;
	}
	.champ-lot {
		margin-bottom: 0.75rem;
	}
	.champ-notes {
		margin-top: 0.75rem;
	}
	.titre-occupants {
		font-size: var(--fs-md);
		font-weight: 600;
	}
	.occupants-editor {
		border: 1px solid var(--color-border);
		border-radius: 6px;
		padding: 0.5rem 0.75rem;
		margin-bottom: 0.25rem;
	}
	.occupants-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 0.5rem;
	}
	.occupant-row {
		display: flex;
		gap: 0.5rem;
		align-items: center;
		margin-bottom: 0.4rem;
	}
	.select-role {
		min-width: 180px;
		flex-shrink: 0;
	}
	.select-user {
		flex: 1;
		min-width: 0;
	}

	@media (max-width: 767px) {
		.occupant-row {
			flex-wrap: wrap;
		}
		.select-role {
			min-width: 140px;
		}
	}
</style>

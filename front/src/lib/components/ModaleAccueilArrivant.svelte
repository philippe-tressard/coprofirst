<!--
  **Accueillir un arrivant déjà inscrit** — la modale de l'onglet Utilisateurs
  qui déclenche les actions d'accueil : bienvenue, consignes, étiquette de boîte
  aux lettres (syndic), interphone (CS).

  Extraite d'`OngletUtilisateurs` le 30/09/2026 (#779) : elle a son état, son
  envoi et son rendu, et ne reçoit que le compte visé.

  ⚠️ C'est une MODALE, et elle le reste à dessein : un geste sur un utilisateur
  EXISTANT, déclenché depuis la liste des comptes, pas la correction d'un objet
  en place (#889). `lint:geste-edition` le déclare (liste `MODALES`).
-->
<script lang="ts">
	import { messageErreur } from '#lib/erreurs.ts';
	import { createEventDispatcher } from 'svelte';
	import { admin as adminApi, type User } from '#lib/api/index.ts';
	import BienvenueAuGroupe from '#lib/components/BienvenueAuGroupe.svelte';
	import { annonceDuGroupe } from '#lib/comptes.ts';
	import Modale from '#lib/components/Modale.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let utilisateur: User;
	export let batimentsMap: Record<number, string> = {};

	const dispatch = createEventDispatcher<{ fermer: void }>();
	const fermer = () => dispatch('fermer');

	let batiment = utilisateur.batiment_id ? (batimentsMap[utilisateur.batiment_id] ?? '') : '';
	let ancienResident = '';
	let whatsapp = true;
	let envoi = false;

	async function lancer() {
		envoi = true;
		try {
			const rendu = await adminApi.accueilArrivant(utilisateur.id, {
				batiment: batiment || null,
				ancien_resident: ancienResident || null,
				partager_whatsapp: whatsapp,
			});
			toast(
				'success',
				$t("Actions d'accueil envoyées pour {nom}.", { nom: utilisateur.nom_affiche }),
			);
			const groupe = annonceDuGroupe(rendu.groupe);
			if (groupe) toast(groupe.ton, groupe.texte);
			fermer();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			envoi = false;
		}
	}
</script>

<Modale
	edition
	titre={$t('🏠 Accueil nouvel arrivant')}
	classeBoite="modal-box card"
	styleBoite="max-width:480px"
	on:fermer={fermer}
>
	<p class="nom-arrivant">
		<strong>{utilisateur.nom_affiche}</strong>
	</p>
	<p class="effet-envoi">
		{$t(
			"Déclenche : bienvenue, consignes de copropriété, demande d'étiquette BAL (syndic), demande d'interphone (CS), avec copie des démarches au résident.",
		)}
	</p>
	<div class="form-grid form-grid-2 grille-arrivant">
		<label class="field">
			{$t('Bâtiment / logement')}
			<input bind:value={batiment} placeholder={$t('Ex: Bât. A, Apt. 12…')} />
		</label>
		<label class="field">
			{$t('Ancien résident')}
			<input bind:value={ancienResident} placeholder={$t("Nom de l'ancien occupant…")} />
		</label>
	</div>
	<BienvenueAuGroupe bind:whatsapp />
	<div class="modal-footer">
		<button class="btn btn-outline" on:click={fermer}>{$t('Annuler')}</button>
		<button class="btn btn-primary" disabled={envoi} on:click={lancer}>
			{envoi ? $t('En cours…') : $t("Lancer les actions d'accueil")}
		</button>
	</div>
</Modale>

<style>
	.nom-arrivant {
		font-size: var(--fs-md);
		margin-bottom: 0.1rem;
	}
	.effet-envoi {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin-bottom: 0.75rem;
	}
	.grille-arrivant {
		margin-bottom: 0.75rem;
	}
</style>

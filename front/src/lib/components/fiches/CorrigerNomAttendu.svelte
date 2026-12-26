<!--
  Le nom noté d'un acheteur sans compte, corrigé ou effacé à sa demande (#4129) : le texte
  qu'on lui remet lui promet ce droit. `change` : la fiche est à relire.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { ventes as api, type AcheteurSansCompte } from '#lib/api/index.ts';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { confirmerPuis } from '#lib/confirmation.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import ChampsNom from './ChampsNom.svelte';

	export let venteId: number;
	export let partie: AcheteurSansCompte;

	const dispatch = createEventDispatcher<{ change: void; annule: void }>();
	let saisie = { nom: partie.nom_note, prenom: partie.prenom_note ?? '' };
	let enCours = false;

	async function enregistrer() {
		enCours = true;
		const fait = await tenter(
			() => api.corrigerNomAcheteur(venteId, partie.id, saisie),
			$t('Nom corrigé'),
		);
		enCours = false;
		if (fait) dispatch('change');
	}

	const effacer = () =>
		confirmerPuis(
			{
				titre: $t('Effacer le nom'),
				message: $t(
					'Le nom « {nom} » sera effacé. La vente reste enregistrée, mais le site ne pourra plus reconnaître l’acheteur : il faudra relier son compte au lot depuis l’administration.',
					{ nom: partie.nom },
				),
				libelleConfirmer: $t('Effacer le nom'),
				danger: true,
			},
			$t('Nom effacé'),
			async () => {
				await api.corrigerNomAcheteur(venteId, partie.id, { nom: null, prenom: null });
				dispatch('change');
			},
		);
</script>

<form on:submit|preventDefault={enregistrer}>
	<ChampsNom
		nom={saisie.nom}
		prenom={saisie.prenom}
		onSaisie={(champs) => (saisie = { ...saisie, ...champs })}
	/>
	<button type="button" class="btn btn-xs btn-outline" disabled={enCours} on:click={effacer}>
		{$t('Effacer le nom')}
	</button>
	<PiedFormulaire {enCours} desactive={!saisie.nom.trim()} on:annule />
</form>

<!--
  « Votre arrivée ou votre achat », au profil (#4130) : les questions facultatives de
  l'inscription, données plus tard, relues ou corrigées. La carte se propose sans insister —
  ni alerte ni relance —, et la société se modifie avec les informations personnelles.
-->
<script lang="ts">
	import { arrivees, type ArriveeDeclaree } from '#lib/api/index.ts';
	import { arriveeAEnvoyer, questionsDe, saisieDepuis } from '#lib/arrivee-declaree.ts';
	import { confirmerPuis } from '#lib/confirmation.ts';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import ChampsArrivee from './ChampsArrivee.svelte';
	import RecapArrivee from './RecapArrivee.svelte';

	export let statut: string;
	/** Lue par la page, qui la passe aussi à la démarche d'arrivée. `null` : illisible. */
	export let arrivee: ArriveeDeclaree | null;

	let ouvert = false;
	let enCours = false;
	let saisie = saisieDepuis();

	function ouvrir() {
		saisie = saisieDepuis(arrivee);
		ouvert = true;
	}

	async function enregistrer() {
		enCours = true;
		const fait = await tenter(async () => {
			arrivee = await arrivees.enregistrerLaMienne(
				arriveeAEnvoyer(saisie, statut, { avecSociete: false }),
			);
		}, $t('Réponses enregistrées'));
		enCours = false;
		if (fait) ouvert = false;
	}

	/** Un envoi vide efface tout ; la société, elle, reste avec les informations personnelles. */
	const effacer = () =>
		confirmerPuis(
			{
				titre: $t('Effacer mes réponses'),
				message: $t('Le conseil syndical ne les lira plus. Vous pourrez répondre à nouveau.'),
				libelleConfirmer: $t('Effacer mes réponses'),
				danger: true,
			},
			$t('Réponses effacées'),
			async () => {
				arrivee = await arrivees.enregistrerLaMienne(
					arriveeAEnvoyer(saisieDepuis(), statut, { avecSociete: false }),
				);
			},
		);
</script>

{#if arrivee && !questionsDe(statut).aucune}
	<section class="card mon-arrivee">
		<h2 class="section-title">{$t('Votre arrivée ou votre achat')}</h2>
		{#if ouvert}
			<ChampsArrivee
				uid="mon-arrivee"
				{statut}
				bind:saisie
				avecSociete={false}
				ancienInutile={arrivee.ancien_inutile}
				interphoneInutile={arrivee.interphone_inutile}
			/>
			<PiedFormulaire
				{enCours}
				soumission={false}
				on:annule={() => (ouvert = false)}
				on:enregistre={enregistrer}
			/>
		{:else}
			{#if arrivee.renseignee}
				<RecapArrivee {arrivee} {statut} avecSociete={false} />
				{#if arrivee.traitee}
					<p class="aide">{$t('Le conseil syndical a traité vos réponses.')}</p>
				{/if}
			{:else}
				<p class="aide">
					{$t(
						'Vous venez d’emménager ou d’acheter ? Dites-le au conseil syndical : il mettra vos lots et vos accès à jour plus facilement. Tout est facultatif.',
					)}
				</p>
			{/if}
			<button type="button" class="btn btn-outline btn-sm" on:click={ouvrir}>
				{arrivee.renseignee ? $t('Modifier') : $t('Répondre')}
			</button>
			{#if arrivee.renseignee}
				<button type="button" class="btn btn-outline btn-sm" on:click={effacer}>
					{$t('Effacer mes réponses')}
				</button>
			{/if}
		{/if}
	</section>
{/if}

<style>
	.mon-arrivee {
		margin-bottom: 1.5rem;
	}
	.btn {
		margin-top: 0.5rem;
	}
</style>

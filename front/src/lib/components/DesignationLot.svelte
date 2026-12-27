<!--
  Ce qu'on corrige à la main dans la désignation d'UN lot — Admin › Copropriété › Lots.

  Trois champs, chacun enregistré en le quittant : le nom courant (#3959), la porte ou la
  place (#3860), l'étage (#4217). Le reste vient de l'acte. Ce qu'un import de l'état
  descriptif en fait diffère, et l'aide de chaque champ le dit : il garde le nom courant,
  réécrit la porte, et réécrit l'étage seulement si son fichier donne un niveau.
-->
<script lang="ts">
	import { toast } from '#lib/components/Toast.svelte';
	import { lotsAdmin, type MonLot } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { ETAGE_MAX, ETAGE_MIN, nombreOuNull } from '#lib/utils.ts';

	export let lot: MonLot;
	/** Reçoit les seules valeurs que l'API rend, à reporter dans la liste. */
	export let onCorrige: (id: number, rendu: Partial<MonLot>) => void;

	type Champ = 'nom' | 'porte' | 'etage';
	/** Le champ qui s'enregistre. */
	let enCours: Champ | null = null;

	/** Enregistre un champ, et rend au parent ce que l'API en dit — ces seules valeurs :
	 *  deux champs quittés coup sur coup ne s'effacent pas l'un l'autre. */
	async function corriger(champ: Champ, envoi: () => Promise<Partial<MonLot>>, succes: string) {
		enCours = champ;
		try {
			onCorrige(lot.id, await envoi());
			toast('success', succes);
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enCours = null;
		}
	}

	const corrigerPorte = (saisie: string) =>
		corriger(
			'porte',
			() => lotsAdmin.corrigerPorte(lot.id, saisie),
			$t('Porte ou place du lot {numero} enregistrée', { numero: lot.numero }),
		);

	const nommer = (saisie: string) =>
		corriger(
			'nom',
			() => lotsAdmin.nommer(lot.id, saisie),
			$t('Nom courant du lot {numero} enregistré', { numero: lot.numero }),
		);

	/** L'étage (#4217). Un champ numérique illisible (« - ») se lit vide : l'envoyer
	 *  effacerait l'étage, d'où le contrôle du navigateur d'abord. */
	function corrigerEtage(saisie: HTMLInputElement) {
		if (!saisie.checkValidity()) {
			toast(
				'error',
				$t('Étage attendu : un nombre entier, de {min} à {max}.', {
					min: ETAGE_MIN,
					max: ETAGE_MAX,
				}),
			);
			return;
		}
		return corriger(
			'etage',
			() => lotsAdmin.corrigerEtage(lot.id, nombreOuNull(saisie.value)),
			$t('Étage du lot {numero} enregistré', { numero: lot.numero }),
		);
	}
</script>

<div class="field champ saisie-au-doigt">
	<label for="lot-nom-{lot.id}">{$t('Nom courant')}</label>
	<input
		id="lot-nom-{lot.id}"
		type="text"
		maxlength="60"
		value={lot.nom_courant ?? ''}
		disabled={enCours === 'nom'}
		aria-describedby="lot-nom-aide-{lot.id}"
		on:change={(e) => nommer(e.currentTarget.value)}
	/>
	<p class="aide" id="lot-nom-aide-{lot.id}">
		{$t(
			'Le nom que les résidents emploient, affiché avec le numéro du lot. Enregistré en quittant le champ ; un import de l’état descriptif le garde.',
		)}
	</p>
	{#if lot.designation_reglement}
		<p class="aide">
			{$t('Désignation du règlement : {designation}', {
				designation: lot.designation_reglement,
			})}
		</p>
	{/if}
</div>
<div class="field champ saisie-au-doigt">
	<label for="lot-porte-{lot.id}">{$t('Porte ou place')}</label>
	<input
		id="lot-porte-{lot.id}"
		type="text"
		value={lot.numero_usage ?? ''}
		disabled={enCours === 'porte'}
		aria-describedby="lot-porte-aide-{lot.id}"
		on:change={(e) => corrigerPorte(e.currentTarget.value)}
	/>
	<p class="aide" id="lot-porte-aide-{lot.id}">
		{$t(
			'Enregistrée en quittant le champ. Un prochain import de l’état descriptif la réécrit depuis son fichier : corrigez-le aussi.',
		)}
	</p>
</div>
<div class="field champ saisie-au-doigt">
	<label for="lot-etage-{lot.id}">{$t('Étage')}</label>
	<input
		id="lot-etage-{lot.id}"
		type="number"
		step="1"
		min={ETAGE_MIN}
		max={ETAGE_MAX}
		value={lot.etage ?? ''}
		disabled={enCours === 'etage'}
		aria-describedby="lot-etage-aide-{lot.id}"
		on:change={(e) => corrigerEtage(e.currentTarget)}
	/>
	<p class="aide" id="lot-etage-aide-{lot.id}">
		{$t(
			'0 = rez-de-chaussée, -1 = premier sous-sol ; vide, l’étage n’est pas connu. Enregistré en quittant le champ. Un prochain import de l’état descriptif le réécrit si son fichier donne un niveau.',
		)}
	</p>
</div>

<style>
	.champ {
		margin-bottom: 0.75rem;
	}
</style>

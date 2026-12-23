<!--
  **Qui a le badge en main** (#3958) : le locataire du bail du lot, inscrit ou non, ou un
  compte de la copropriété.

  Un locataire que le conseil a saisi dans « Baux » n'a souvent pas de compte : il ne
  figurait pas dans la liste. Il y est par son BAIL, qui sait son nom ; un locataire qui a
  un compte y est aussi par son bail, et n'est pas proposé deux fois. Sans lot choisi, les
  locataires de tous les baux en cours sont proposés, et en choisir un pose son lot.

  Les règles de la saisie vivent dans `#lib/saisie-acces` ; ce champ ne fait que les lier.
-->
<script lang="ts">
	import { libelleLotPourBadge, type LotPourBadge } from '#lib/imports-acces.ts';
	import {
		confierAuLocataire,
		locatairesProposes,
		suivreLeLot,
		type BailEnMain,
		type SaisieAcces,
	} from '#lib/saisie-acces.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { nombreOuNull } from '#lib/utils.ts';
	import { t } from '#lib/i18n/index.ts';

	export let saisie: SaisieAcces;
	/** Les comptes de la copropriété. */
	export let porteurs: { id: number; affiche: string }[] = [];
	/** Les baux de la résidence : leurs locataires, avec ou sans compte. */
	export let baux: BailEnMain[] = [];
	/** Les lots, pour dire lequel chacun loue quand aucun n'est encore choisi. */
	export let lots: LotPourBadge[] = [];

	const PREFIXE_BAIL = 'bail:';

	//  Le lot a changé : le locataire du lot d'avant n'est plus proposé, donc plus retenu.
	let lotVu = saisie.lot_id;
	$: if (saisie.lot_id !== lotVu) {
		lotVu = saisie.lot_id;
		saisie = suivreLeLot(saisie, baux);
	}

	$: locataires = locatairesProposes(saisie, baux);
	$: comptes = porteurs.filter((p) => !locataires.some((b) => b.locataire_id === p.id));
	$: valeur = saisie.bail_id
		? `${PREFIXE_BAIL}${saisie.bail_id}`
		: saisie.porteur_id
			? String(saisie.porteur_id)
			: '';

	const lotLoue = (b: BailEnMain, liste: LotPourBadge[]) => {
		const lot = liste.find((l) => l.id === b.lot_id);
		return lot ? libelleLotPourBadge({ ...lot, coproprietaire: null }) : '';
	};

	function choisir(choix: string) {
		const bail = choix.startsWith(PREFIXE_BAIL)
			? baux.find((b) => b.id === nombreOuNull(choix.slice(PREFIXE_BAIL.length)))
			: undefined;
		saisie = bail
			? confierAuLocataire(saisie, bail)
			: { ...saisie, bail_id: null, porteur_id: nombreOuNull(choix) };
		lotVu = saisie.lot_id;
	}
</script>

<label class="field champ-large">
	{$t('En main')}
	<select value={valeur} on:change={(e) => choisir(e.currentTarget.value)}>
		<option value="">{$t('— personne de connu —')}</option>
		{#if locataires.length}
			<optgroup label={$t('Locataires (Baux)')}>
				{#each locataires as b (b.id)}
					{@const lot = lotLoue(b, lots)}
					<option value="{PREFIXE_BAIL}{b.id}">
						{[b.locataire_nom_affiche, lot].filter(Boolean).join(SEPARATEUR.tiret)}
					</option>
				{/each}
			</optgroup>
		{/if}
		<optgroup label={$t('Comptes')}>
			{#each comptes as p (p.id)}
				<option value={String(p.id)}>{p.affiche}</option>
			{/each}
		</optgroup>
	</select>
	<span class="aide">
		{$t(
			"Qui l'a en main, si on le sait. Les locataires viennent de l'onglet Baux, inscrits ou non.",
		)}
	</span>
</label>

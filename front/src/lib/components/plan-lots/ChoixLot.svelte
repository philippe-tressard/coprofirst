<!--
  Le menu d'où l'on prend un lot à dessiner (#3931, #3932) : ceux de l'étage d'abord, les autres
  ensuite (duplex, lots réunis). Un lot déjà dessiné est dit tel, et reste proposé. Le menu revient
  à vide après chaque choix : il ajoute, il ne garde rien.
-->
<script lang="ts">
	import type { LotAPlacer } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import { nombreOuNull } from '#lib/utils.ts';

	export let id: string;
	export let lots: LotAPlacer[];
	/** Les lots posés sur ce niveau, dans le dessin en cours. */
	export let poses: Set<number>;
	export let onChoisir: (lot: number) => void;

	$: listes = [
		{ titre: $t('À cet étage'), lots: lots.filter((l) => l.au_niveau) },
		{ titre: $t('Ailleurs'), lots: lots.filter((l) => !l.au_niveau) },
	].filter((g) => g.lots.length);

	function choisir(champ: HTMLSelectElement) {
		const lot = nombreOuNull(champ.value);
		champ.value = '';
		if (lot !== null) onChoisir(lot);
	}
</script>

<select {id} value="" on:change={(e) => choisir(e.currentTarget)}>
	<option value="">{$t('Choisir un lot…')}</option>
	{#each listes as g (g.titre)}
		<optgroup label={g.titre}>
			{#each g.lots as l (l.id)}
				<option value={l.id}>
					{poses.has(l.id) || l.place
						? $t('{lot} (déjà dessiné)', { lot: l.nom_du_lot })
						: l.nom_du_lot}
				</option>
			{/each}
		</optgroup>
	{/each}
</select>

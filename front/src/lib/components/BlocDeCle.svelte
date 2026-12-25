<!--
  **Une clé de charges en bloc** — son libellé, le total et le pourcentage, ce qu'elle
  finance, son libellé sur l'appel de fonds, combien de lots y contribuent, puis la part de
  chaque lot (#2251, #2252) — celle du lot choisi, surlignée (#3976, #4034).

  Écrit ici UNE fois pour les deux endroits de `TableauCharges` qui montrent une clé hors du
  tableau : la vue en blocs du téléphone, et les clés prévues au règlement que le syndic
  n'appelle pas en ce moment.
-->
<script lang="ts">
	import type { ColonneDeLot, LigneDeCle } from '#lib/api/index.ts';
	import { partDuLot } from '#lib/charges-lots.ts';
	import { fmtNombre, fmtPartEnPourcent } from '#lib/utils.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let ligne: LigneDeCle;
	export let colonnes: ColonneDeLot[];
	/** Le lot dont la part se surligne — `null` : aucun. */
	export let lotChoisi: number | null = null;

	$: parts = colonnes.filter((c) => partDuLot(ligne, c.lot_id) !== undefined);
</script>

<div class="bloc-entete">
	<span class="cle">{ligne.libelle}</span>
	<span class="valeur">
		<strong>
			{fmtNombre(ligne.total)}/{fmtNombre(ligne.denominateur)}
		</strong>{SEPARATEUR.point}{fmtPartEnPourcent(ligne.total, ligne.denominateur)}
	</span>
</div>
{#if ligne.description}<span class="detail">{ligne.description}</span>{/if}
{#if ligne.libelle_syndic}
	<span class="detail">
		{$t('Sur l’appel de fonds : {libelle}', { libelle: ligne.libelle_syndic })}
	</span>
{/if}
{#if ligne.nb_lots > 1}
	<span class="detail">{$t('{n} lots y contribuent', { n: fmtNombre(ligne.nb_lots) })}</span>
{/if}
<span class="detail">
	{#each parts as c, i (c.lot_id)}{#if i}{SEPARATEUR.point}{/if}<span
			class:surligne={lotChoisi === c.lot_id}
			aria-current={lotChoisi === c.lot_id ? 'true' : undefined}
		>
			{c.nom}&nbsp;:&nbsp;{fmtNombre(partDuLot(ligne, c.lot_id))}
		</span>{/each}
</span>

<style>
	.bloc-entete {
		display: flex;
		justify-content: space-between;
		gap: 0.75rem;
	}
	.cle {
		font-weight: 600;
	}
	/*  « 100/10 006 · 1,00 % » se lit d'un trait : c'est le libellé qui passe à la ligne. */
	.valeur {
		white-space: nowrap;
	}
	.detail {
		display: block;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		line-height: 1.4;
		margin-top: 0.15rem;
	}
	/*  Le même aplat que la colonne du tableau, et jamais la couleur seule : la part est en
	    gras, soulignée d'un trait — elle se trouve sans chercher dans une longue liste. */
	.surligne {
		background: var(--color-primary-light);
		color: var(--color-text);
		font-weight: 700;
		border-bottom: 2px solid var(--color-primary);
		transition: background-color var(--duree-apparition) var(--ease-out);
	}
</style>

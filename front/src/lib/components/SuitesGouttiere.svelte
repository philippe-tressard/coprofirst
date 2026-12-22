<!--
  SuitesGouttiere.svelte — le NOMBRE DE SUITES d'un dossier, dans sa gouttière.

  ## Pourquoi (21/12/2026, maquette B « Gouttière », choisie parmi cinq, #3853)

  Le compte « La suite · n » ne se lisait qu'en dépliant la carte. La gouttière
  dit déjà QUAND et CE QUE C'EST ; elle dit aussi COMBIEN de suites, sous le
  classement (et sous la vignette d'échéance au Fil, n° 81), au Fil comme dans
  Dossiers — le même composant pour les deux cartes.

  🔴 Le nombre n'est PAS compté ici : le serveur le sert pour ce lecteur
  (`nombre_suites`, `utils/nombre_suites`), le même que la rubrique « La suite »
  de la carte dépliée. L'app iOS et l'app Android le lisent tel quel. Zéro suite :
  rien n'est rendu.

  Rendu dans le créneau `gouttiere` de `CarteListe`. Au téléphone la gouttière est
  une LIGNE : le compte s'y couche, à la suite du classement.
-->
<script lang="ts">
	import Icon from './Icon.svelte';
	import { fmtNombre } from '#lib/utils.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	/** Le nombre de suites servi — rien n'est rendu sans au moins une. */
	export let nombre: number | null | undefined = 0;

	$: n = nombre ?? 0;
</script>

{#if n > 0}
	<span class="suites" title={$t('Suites du dossier')}>
		<Icon name="clock" size={11} />
		<strong class="s-nombre">{fmtNombre(n)}</strong>
		<span class="s-mot">{$tn('suite', 'suites', n)}</span>
	</span>
{/if}

<style>
	/*  Une pastille d'UNE ligne sous le classement, de la teinte de la carte : sur
	    trois étages (icône, nombre, mot), elle grandissait la carte basse d'autant
	    (constaté à l'écran, 21/12/2026). « 12 suites » tient dans les cinq rem. */
	.suites {
		display: inline-flex;
		align-items: center;
		gap: 0.2rem;
		margin-top: 0.3rem;
		padding: 0.1rem 0.35rem;
		border-radius: var(--radius);
		background: color-mix(in srgb, var(--nature-fort, var(--color-primary)) 10%, transparent);
		color: var(--nature-fort, var(--color-primary));
		white-space: nowrap;
	}
	.s-nombre {
		font-size: var(--fs-sm);
		font-weight: 700;
		font-variant-numeric: lining-nums tabular-nums;
	}
	.s-mot {
		font-size: var(--fs-2xs);
		font-weight: 600;
	}

	/*  Au pouce, la gouttière est une ligne : la pastille s'y range, sans marge. */
	@media (max-width: 480px) {
		.suites {
			margin-top: 0;
		}
		.s-mot {
			font-size: var(--fs-sm);
		}
	}
</style>

<!--
  BandeauEpingle.svelte — le bandeau « 📌 Épinglé » : ce qu'il ne faut pas perdre
  de vue, mis à part en tête de l'écran.

  ## Pourquoi un composant (18/12/2026, arbitrage n° 94, #3713)

  Il vivait dans la page d'accueil seule. Signalé à l'écran sur la liste
  Dossiers : « on ne comprend pas que ces 2 affaires sont épinglées » — la liste
  les tenait en tête sans le dire. Le même objet se lit pareil sur ses deux
  rendus (arbitrage n° 93) : la liste prend donc le bandeau de l'accueil, et non
  une variante. Recopié, il aurait divergé au premier réglage.

  Registre volontairement CALME : ni rouge ni alerte. Les urgences signalent ce
  qui brûle ; ce bandeau répond à « qu'est-ce qu'il ne faut pas perdre de vue ? ».
  Délibérément sobre : gris et bleu de la charte, aucune animation — il se
  distingue de la liste sans entrer en concurrence avec les urgences.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';
</script>

<section class="epingle-bloc" aria-labelledby="titre-epingle">
	<h2 class="epingle-titre" id="titre-epingle">📌 {$t('Épinglé')}</h2>
	<slot />
</section>

<style>
	.epingle-bloc {
		background: var(--color-bg);
		border: 1px solid var(--color-border);
		border-left: 4px solid var(--color-primary);
		border-radius: var(--radius);
		padding: 0.75rem 1rem 1rem;
		margin-bottom: 1rem;
	}
	.epingle-titre {
		font-size: var(--fs-2xs);
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--color-text-muted);
		margin: 0 0 0.25rem;
	}
</style>

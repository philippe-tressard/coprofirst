<!--
  SqueletteAccueil.svelte — la silhouette de l'accueil pendant son chargement :
  l'en-tête, les raccourcis, puis des cartes.

  Sortie de la page d'accueil avec ses styles (#4429, 31/12/2026) : elle ne dépend
  d'aucune donnée, et la page approchait son plafond de 500 lignes.
-->
<div class="skeleton-wrap">
	<div class="skel skel-header"></div>
	<div class="skel skel-subtitle"></div>
	<div class="skel-row">
		<div class="skel skel-kpi"></div>
		<div class="skel skel-kpi"></div>
		<div class="skel skel-kpi"></div>
	</div>
	<div class="skel skel-card"></div>
	<div class="skel skel-card"></div>
	<div class="skel skel-card short"></div>
</div>

<style>
	@keyframes shimmer {
		0% {
			background-position: -400px 0;
		}
		100% {
			background-position: 400px 0;
		}
	}
	.skeleton-wrap {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}
	.skel {
		border-radius: var(--radius);
		background: linear-gradient(
			90deg,
			var(--color-border) 25%,
			var(--color-neutre-bordure) 37%,
			var(--color-border) 63%
		);
		background-size: 800px 100%;
		animation: shimmer 1.4s ease infinite;
	}
	.skel-header {
		height: 2rem;
		width: 60%;
	}
	.skel-subtitle {
		height: 1rem;
		width: 40%;
	}
	.skel-row {
		display: flex;
		gap: 0.75rem;
	}
	.skel-kpi {
		height: 5rem;
		flex: 1;
	}
	.skel-card {
		height: 4.5rem;
	}
	.skel-card.short {
		width: 70%;
	}
</style>

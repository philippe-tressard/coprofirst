<!--
  Une **case** du schéma en coupe (#3855) : un lot, nommé par sa porte ou sa place quand
  elle est connue, sinon par son numéro d'acte. La case mène à la fiche du lot
  (Espace CS › Fiches), qui ramène au schéma par son lien « Voir sur le plan des lots ».

  `allume` : le lot que l'adresse désigne (`?lot=`), ou que la recherche retrouve.
-->
<script lang="ts">
	import type { CaseLotCoupe } from '#lib/api/index.ts';
	import { lienDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';

	export let lot: CaseLotCoupe;
	export let allume = false;

	$: repere = lot.numero_usage ?? lot.numero;
	//  Le nom lu dit déjà la porte, sauf quand un nom courant l'y remplace (#3975).
	$: nom =
		lot.nom_courant && lot.numero_usage
			? $t('{nom}, n° {porte}', { nom: lot.nom_du_lot, porte: lot.numero_usage })
			: lot.nom_du_lot;
</script>

<a
	id="lot-{lot.id}"
	class="case-lot"
	class:allume
	href={lienDeFiche('lot', lot.id)}
	aria-label={nom}
	title={nom}
	aria-current={allume ? 'location' : undefined}
>
	<span class="repere">{repere}</span>
	<span class="detail">
		{#if lot.numero_usage}{$t('lot {n}', { n: lot.numero })}{:else}{lot.libelle_nature}{/if}
	</span>
</a>

<style>
	.case-lot {
		display: inline-flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		min-width: 3.5rem;
		min-height: 2.75rem;
		padding: 0.25rem 0.5rem;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		background: var(--color-surface);
		color: var(--color-text);
		text-decoration: none;
		line-height: 1.15;
	}
	.repere {
		font-weight: 600;
		font-size: var(--fs-base);
	}
	.detail {
		font-size: var(--fs-2xs);
		color: var(--color-text-muted);
	}
	.case-lot:focus-visible {
		outline: 2px solid var(--color-primary);
		outline-offset: 2px;
	}
	.case-lot.allume {
		border-color: var(--color-accent);
		background: var(--color-accent);
		color: var(--color-sur-accent);
	}
	.case-lot.allume .detail {
		color: var(--color-sur-accent);
	}
	@media (hover: hover) and (pointer: fine) {
		.case-lot:hover {
			border-color: var(--color-primary);
		}
	}
</style>

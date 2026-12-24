<!--
  **Qui a le badge en main, hors de tout compte** — la personne extérieure à qui le lot
  l'a confié (#3777) : « 🤝 Infirmière — Odile MERCIER », et ses coordonnées si elles
  ont été données.

  Une seule mise en forme, pour l'écran du conseil (`TableParcAcces`) et pour celui du
  copropriétaire (`MesAcces`) : deux rendus du même objet divergeraient au premier
  champ ajouté.
-->
<script lang="ts">
	import type { PersonneExterieure } from '#lib/api/acces.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import LiensContact from './LiensContact.svelte';

	/** Ses coordonnées manquent sur « Ma fiche » (#4026) : le serveur n'y sert que son nom. */
	export let personne:
		(Pick<PersonneExterieure, 'fonction' | 'nom'> & Partial<PersonneExterieure>) | null;
</script>

{#if personne}
	<span class="mention-personne">
		<span class="badge badge-gray">{$t('Personne extérieure')}</span>
		<span>{personne.fonction}{SEPARATEUR.tiret}{personne.nom}</span>
		<LiensContact telephone={personne.telephone} courriel={personne.courriel} />
	</span>
{/if}

<style>
	.mention-personne {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.15rem 0.4rem;
		margin-top: 0.2rem;
		font-size: var(--fs-sm);
	}
	.mention-personne :global(a) {
		color: var(--color-primary);
	}
</style>

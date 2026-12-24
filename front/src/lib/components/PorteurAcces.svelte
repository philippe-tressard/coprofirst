<!--
  **Qui a un badge en main**, tel que le conseil le lit — le nom, puis ce qui le nuance :
  « Chez le locataire » (nommé quand un bail le lui a confié, compte ou non), « Sans compte » (nommé par le fichier des lots : il ne voit pas ce
  badge), « Prestataire » (l'entreprise qui le détient, ni lot ni compte), et la personne
  extérieure à qui le lot l'a confié (#3777).

  Une seule mise en forme, pour le parc (`TableParcAcces`) et pour la fiche du conseil
  (`fiches/AccesFiche`, #3780) : la cellule était écrite dans le premier, et la seconde
  l'aurait recopiée. Le NOM est un slot : la fiche en fait un lien vers la personne.
-->
<script lang="ts">
	import type { ComponentProps } from 'svelte';
	import MentionPersonneExterieure from '#lib/components/MentionPersonneExterieure.svelte';
	import type { AccesAdmin } from '#lib/api/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Le conseil sait en plus si le porteur a un compte et s'il est prestataire. */
	export let acces: Pick<AccesAdmin, 'porteur_nom' | 'chez_locataire' | 'locataire_nom'> &
		Partial<Pick<AccesAdmin, 'porteur_sans_compte' | 'prestataire_id'>> & {
			personne_exterieure: ComponentProps<MentionPersonneExterieure>['personne'];
		};
</script>

<slot>{acces.porteur_nom}</slot>
{#if acces.chez_locataire}
	<span class="badge badge-blue pastille">
		{$t('Chez le locataire')}{#if acces.locataire_nom}{SEPARATEUR.tiret}{acces.locataire_nom}{/if}
	</span>
{/if}
{#if acces.porteur_sans_compte}
	<span class="badge badge-gray pastille">{$t('Sans compte')}</span>
{/if}
{#if acces.prestataire_id}
	<span class="badge badge-gray pastille">{$t('Prestataire')}</span>
{/if}
<MentionPersonneExterieure personne={acces.personne_exterieure} />

<style>
	.pastille {
		font-size: var(--fs-2xs);
		margin-left: 0.35rem;
	}
</style>

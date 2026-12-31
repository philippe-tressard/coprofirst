<!--
  Qui a eu cette clé ou ce matériel avant (#4362), lu quand on déplie. La conservation efface
  les noms au bout d'un an — trois pour le dernier : ce que l'API ne rend plus n'est plus
  nulle part.

  L'emprunteur rend d'ordinaire lui-même (#4436) : qui a enregistré le retour ne se dit que si
  c'est un autre, comme « noté par » pour la prise (`LigneDetention`).
-->
<script lang="ts">
	import { materiel as materielApi, type Detention } from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { fmtDatetime } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let objetId: number;

	let ouvert = false;
	let chargement = false;
	let erreur = '';
	let lignes: Detention[] = [];

	async function basculer() {
		ouvert = !ouvert;
		if (!ouvert) return;
		chargement = true;
		erreur = '';
		try {
			lignes = await materielApi.historique(objetId);
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	}
</script>

<SectionRepliee titre={$t('Qui l’a eu')} {ouvert} surBascule={basculer} enSerie>
	<EtatListe
		{chargement}
		{erreur}
		vide={lignes.length === 0}
		titreErreur={$t('Impossible d’afficher l’historique')}
		titreVide={$t('Personne ne l’a encore rendu')}
	>
		<ul class="liste-bordee">
			{#each lignes as d (d.id)}
				{@const auteur = d.rendu_par_nom !== d.nom ? d.rendu_par_nom : null}
				<li class="ligne">
					<div>
						{d.nom}{#if d.fonction}{SEPARATEUR.tiret}{d.fonction}{/if}
					</div>
					<div class="text-muted-sm">
						{$t('du {debut} au {fin}', {
							debut: fmtDatetime(d.pris_le),
							fin: fmtDatetime(d.rendu_le),
						})}{#if d.perdu}{SEPARATEUR.point}{$t(
								'perdu',
							)}{/if}{#if auteur}{SEPARATEUR.point}{d.perdu
								? $t('noté par {auteur}', { auteur })
								: $t('retour enregistré par {auteur}', { auteur })}{/if}
					</div>
				</li>
			{/each}
		</ul>
	</EtatListe>
</SectionRepliee>

<style>
	.ligne {
		padding: 0.4rem 0.6rem;
		font-size: var(--fs-md);
		overflow-wrap: anywhere;
	}
</style>

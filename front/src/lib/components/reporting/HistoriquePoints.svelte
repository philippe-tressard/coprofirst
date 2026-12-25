<!--
  L'HISTORIQUE DES COMPTES RENDUS du mode (#2082, demandé le 19/10/2026) : les
  points CS / Syndic validés, le plus récent en tête, chacun avec son PDF — celui
  qui a été rangé et envoyé aux présents.

  Entre les graphiques et le point, **plié par défaut** : un `<details>` natif,
  membre de l'accordéon de la page (`unSeulDetailsOuvert`, posé par le layout).
  Il se lit à l'ouverture seulement, et se relit quand un point vient d'être
  validé (`version`).
-->
<script lang="ts">
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import { pointsConseil, type ModePoint, type PointHistorique } from '#lib/api/index.ts';
	import { fmtDate, fmtDatetime } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { ouverturePdf } from '#lib/ouverture-pdf.ts';

	export let mode: ModePoint;
	/** Change quand un point vient d'être validé : l'historique se relit. */
	export let version = 0;

	let ouvert = false;
	let points: PointHistorique[] | null = null;
	let chargement = false;
	let erreur = '';
	const pdf = ouverturePdf();

	async function charger() {
		chargement = true;
		erreur = '';
		try {
			points = await pointsConseil.historique(mode);
		} catch (e) {
			erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			chargement = false;
		}
	}

	//  Lu à la première ouverture, puis à chaque validation (`version`).
	$: if (ouvert) {
		void version;
		charger();
	}
</script>

<details class="report-card historique" bind:open={ouvert}>
	<summary>
		{$t('Historique des comptes rendus')}{#if points}{SEPARATEUR.point}{points.length}{/if}
	</summary>
	{#if chargement || erreur || !points || !points.length}
		<EtatListe
			{chargement}
			{erreur}
			vide={!!points && !points.length}
			titreErreur={$t('Impossible d’afficher l’historique')}
			titreVide={$t('Aucun compte rendu validé')}
			messageVide={$t(
				'Les comptes rendus validés des points CS / Syndic se rangent ici, avec leur PDF.',
			)}
		/>
	{:else}
		<ul class="liste">
			{#each points as p (p.id)}
				<li>
					<span class="quand">{fmtDatetime(p.debut)}</span>
					<span class="muet">
						{p.ou}{SEPARATEUR.point}{$tn('{n} dossier', '{n} dossiers', p.abordees, {
							n: fmtNombre(p.abordees),
						})}
						{#if p.valide_le}{SEPARATEUR.point}{$t('validé le {date}', {
								date: fmtDate(p.valide_le),
							})}{/if}
					</span>
					<button
						type="button"
						class="btn btn-sm btn-outline"
						disabled={$pdf.has(p.id)}
						aria-busy={$pdf.has(p.id)}
						on:click={() => pdf.ouvrir(p.id, () => pointsConseil.pdf(p.id))}
					>
						<IconeAttente enCours={$pdf.has(p.id)}><IconeAction icone="file-text" /></IconeAttente>
						{$t('PDF')}
					</button>
				</li>
			{/each}
		</ul>
	{/if}
</details>

<style>
	.historique {
		margin-bottom: 0.75rem;
	}
	summary {
		cursor: pointer;
		font-weight: 600;
	}
	.liste {
		list-style: none;
		margin: 0.5rem 0 0;
		padding: 0;
	}
	.liste li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.25rem 0.75rem;
		padding: 0.4rem 0;
		border-top: 1px solid var(--color-border);
		font-size: var(--fs-sm);
	}
	.liste .btn {
		margin-left: auto;
	}
	.quand {
		font-weight: 600;
	}
	.muet {
		color: var(--color-text-muted);
	}
</style>

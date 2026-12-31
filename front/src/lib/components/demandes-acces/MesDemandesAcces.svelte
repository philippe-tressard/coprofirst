<!--
  « Mes demandes » d'un résident (#4370) : ce qu'il a demandé, où ça en est, et où retrouver le
  badge remis. Quand le conseil lui demande de relire la liste de ses badges, sa réponse se donne
  ici ; elle ne retient pas sa demande.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { mesDemandesAcces, type DemandeSuivie } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import { essayer } from '#lib/chargement.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { objetDemande, raisonLabel, TEINTES_SUIVI } from '#lib/demandes-acces.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { remplacerParId } from '#lib/utils.ts';

	/** Avance quand une demande part : la liste se relit. */
	export let version = 0;

	let demandes: DemandeSuivie[] | null = null;
	let erreur = '';
	let enCours = false;

	async function lire() {
		[demandes, erreur] = await essayer(mesDemandesAcces.list(), demandes);
	}
	onMount(lire);

	let vue = version;
	$: if (version !== vue) suivre(version);
	function suivre(v: number) {
		vue = v;
		void lire();
	}

	async function confirmerListe(d: DemandeSuivie) {
		enCours = true;
		await tenter(async () => {
			demandes = remplacerParId(demandes ?? [], await mesDemandesAcces.listeVerifiee(d.id));
		}, $t('Merci, le conseil syndical en est informé'));
		enCours = false;
	}
</script>

{#if erreur || demandes?.length}
	<section class="section card">
		<div class="section-header">
			<h2 class="section-title">{$t('Mes demandes')}</h2>
		</div>
		<EtatListe {erreur} titreErreur={$t('Impossible d’afficher vos demandes')}>
			<ul class="liste-bordee">
				{#each demandes ?? [] as d (d.id)}
					<li class="demande">
						<div class="tete">
							<span class="quoi"><strong>{objetDemande(d)}</strong>{SEPARATEUR.tiret}{d.lot}</span>
							<Badge teinte={TEINTES_SUIVI[d.suivi]}>{d.suivi_libelle}</Badge>
						</div>
						<p class="text-muted-sm">
							{$t('Demandé le {date}', { date: fmtDate(d.cree_le) })}
							{#if d.raison}{SEPARATEUR.point}{$t('motif : {motif}', {
									motif: $t(raisonLabel(d.raison)),
								})}{/if}
							{#if d.codes.length}{SEPARATEUR.point}{d.codes.join(', ')}{/if}
						</p>
						{#if d.saisie_par_conseil}
							<p class="text-muted-sm">
								{$t('Enregistrée en votre nom par le conseil syndical.')}
							</p>
						{/if}
						{#if d.remise}<p>{d.remise}</p>{/if}
						{#if d.motif}<p class="commentaire">{d.motif}</p>{/if}
						{#if d.motif_refus}
							<p>{$t('Motif du refus : {motif}', { motif: d.motif_refus })}</p>
						{/if}
						{#if d.a_verifier}
							<EncartAvertissement compact role="note">
								{$t(
									'Le conseil syndical vous demande de relire vos badges et télécommandes : signalez ceux que vous avez perdus, déclarez ceux qui manquent.',
								)}
								<div class="reponse">
									<button
										type="button"
										class="btn btn-sm btn-outline"
										disabled={enCours}
										on:click={() => confirmerListe(d)}
									>
										{$t('Ma liste est à jour')}
									</button>
								</div>
							</EncartAvertissement>
						{/if}
					</li>
				{/each}
			</ul>
		</EtatListe>
	</section>
{/if}

<style>
	.section {
		padding: 1.25rem;
		margin-top: 1rem;
	}
	.demande {
		padding: 0.6rem 0.75rem;
	}
	.demande p {
		margin: 0.2rem 0 0;
		overflow-wrap: anywhere;
	}
	.tete {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.quoi {
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.commentaire {
		white-space: pre-line;
	}
	.reponse {
		margin-top: 0.4rem;
	}
</style>

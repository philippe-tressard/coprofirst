<!--
  La file des **demandes de modification de profil**, dans l'onglet « À traiter »
  de l'administration — sortie d'`OngletATraiter` (#3301), qui touchait son
  plafond de 500 lignes en se traduisant, sur le modèle de
  `DemandesSuppressionATraiter` : la liste arrive liée (`bind:demandes`), la
  pastille de l'onglet l'additionne dès l'ouverture de l'administration, et les
  gestes qui la vident vivent ici.
-->
<script lang="ts">
	import { admin as adminApi, type DemandeProfil } from '#lib/api/index.ts';
	import { libelleStatutAbrege } from '#lib/roles.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtDatetimeShort } from '#lib/date.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import AccepterRefuser from '#lib/components/AccepterRefuser.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let demandes: DemandeProfil[] = [];

	async function approuverDemande(id: number) {
		try {
			const { annonce } = await adminApi.traiterDemandeProfil(id, { action: 'approuver' });
			toast(annonce.ton, annonce.texte);
			demandes = demandes.filter((d) => d.id !== id);
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}

	async function rejeterDemande(id: number, motif: string) {
		try {
			const { annonce } = await adminApi.traiterDemandeProfil(id, {
				action: 'rejeter',
				motif_refus: motif || null,
			});
			toast(annonce.ton, annonce.texte);
			demandes = demandes.filter((d) => d.id !== id);
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}
</script>

<div class="card">
	<table class="table">
		<thead>
			<tr>
				<th>{$t('Résident')}</th><th>{$t('Statut actuel')}</th><th>{$t('Bâtiment actuel')}</th>
				<th>{$t('Changement souhaité')}</th><th>{$t('Motif')}</th><th>{$t('Date')}</th>
				<th>{$t('Actions')}</th>
			</tr>
		</thead>
		<tbody>
			{#each demandes as d (d.id)}
				<tr>
					<td>
						<div class="demandeur">{d.utilisateur_nom}</div>
						<div class="text-muted-sm">
							{d.utilisateur_email}
						</div>
					</td>
					<td>
						<span class="valeur">
							{d.statut_actuel ? libelleStatutAbrege(d.statut_actuel, $t) : '—'}
						</span>
					</td>
					<td><span class="valeur">{d.batiment_actuel ?? '—'}</span></td>
					<td>
						{#if d.statut_souhaite}
							<div class="valeur">
								<PhraseBalisee
									phrase={$t('Type : {statut}')}
									gras={{ statut: libelleStatutAbrege(d.statut_souhaite, $t) }}
								/>
							</div>
						{/if}
						{#if d.batiment_nom_souhaite}
							<div class="valeur">
								<PhraseBalisee
									phrase={$t('Bât. : {batiment}')}
									gras={{ batiment: d.batiment_nom_souhaite }}
								/>
							</div>
						{/if}
					</td>
					<td class="motif-demande">{d.motif ?? '—'}</td>
					<td class="text-muted-md">{fmtDatetimeShort(d.cree_le)}</td>
					<td>
						<div class="action-row">
							<AccepterRefuser
								libelleAccepter={$t('✓ Approuver')}
								libelleRefuser={$t('✗ Rejeter')}
								onAccepter={() => approuverDemande(d.id)}
								onRefuser={(motif) => rejeterDemande(d.id, motif)}
							/>
						</div>
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>

<style>
	.demandeur {
		font-weight: 600;
	}
	.valeur {
		font-size: var(--fs-md);
	}
	.motif-demande {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		max-width: 140px;
		white-space: pre-wrap;
	}
</style>

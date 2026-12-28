<!--
  Les visites comptées SANS NOM (#4287) : qui a répondu « Non, anonyme », sur 30 jours, des
  compteurs non croisés. Le seuil est appliqué par l'API, qui sert aussi les libellés.
-->
<script lang="ts">
	import { admin as adminApi } from '#lib/api/index.ts';
	import type { ComptageAnonyme } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { t } from '#lib/i18n/index.ts';

	let comptage: ComptageAnonyme | null = null;
	let erreur = '';

	async function charger() {
		try {
			comptage = await adminApi.telemetryAnonymes();
		} catch (e) {
			erreur = messageErreur(e, $t('Visites anonymes indisponibles pour le moment.'));
		}
	}
	charger();

	$: tableaux = comptage
		? [
				{ titre: $t('Profil'), lignes: comptage.profils },
				{ titre: $t('Bâtiment'), lignes: comptage.batiments },
				{ titre: $t('Accès'), lignes: comptage.acces },
				{ titre: $t('Appareil'), lignes: comptage.appareils },
				{ titre: $t('Page'), lignes: comptage.pages },
			].filter((tableau) => tableau.lignes.length)
		: [];
</script>

{#if erreur}
	<p class="aide" role="alert">{erreur}</p>
{:else if comptage}
	<div class="anonymes">
		<h3 class="titre">{$t('Visites anonymes, 30 derniers jours')}</h3>
		<p class="aide">
			{#if !comptage.assez}
				{$t('Rien n’est affiché tant que moins de {n} comptes sont anonymes.', {
					n: fmtNombre(comptage.seuil),
				})}
			{:else}
				{$t(
					'Aucun chiffre inférieur à {n} n’est affiché, ni celui d’un groupe de moins de {n} comptes.',
					{
						n: fmtNombre(comptage.seuil),
					},
				)}
			{/if}
		</p>
		<div class="grille">
			{#each tableaux as tableau (tableau.titre)}
				<div class="table-wrap">
					<table class="table">
						<thead>
							<tr><th>{tableau.titre}</th><th class="nombre">{$t('Visites')}</th></tr>
						</thead>
						<tbody>
							{#each tableau.lignes as ligne (ligne.libelle)}
								<tr>
									<td>{ligne.libelle}</td>
									<td class="nombre">{fmtNombre(ligne.total)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/each}
		</div>
	</div>
{/if}

<style>
	.anonymes {
		margin-bottom: 1rem;
	}
	.titre {
		font-size: var(--fs-md);
		margin: 0 0 0.25rem;
	}
	.grille {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
		gap: 0.75rem;
		align-items: start;
	}
</style>

<script lang="ts">
	/**
	 * Top pages de la télémétrie — tableau et sa ligne de total.
	 *
	 * Extrait de `routes/(app)/admin/+page.svelte` le 13/08/2026 : le total des
	 * vues manquait (signalé par l'utilisateur), et ce fichier dépasse 2 200
	 * lignes — le contrôle de modularité refuse qu'il grossisse. L'étoffer sur
	 * place aurait été refusé au pré-check ; le découper est ce que la règle
	 * « au fil de l'eau » demande.
	 *
	 * Son intitulé passe par `PanneauTelemetrie` depuis le 03/10/2026 :
	 * `.titre-panneau`, écrit ici, était la copie au caractère près de l'intitulé
	 * des autres panneaux. Un BLOC de la section « Fréquentation », pas une
	 * section : l'onglet regroupe graphe, top pages et utilisateurs actifs.
	 */
	import Infobulle from '#lib/components/Infobulle.svelte';
	import PanneauTelemetrie from '#lib/components/PanneauTelemetrie.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { fmtNombre, fmtPartEnPourcent } from '#lib/utils.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import type { PageTelemetrie } from '#lib/api/index.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	export let pages: PageTelemetrie[] = [];

	/** Vues comptées ici mais rattachées à aucun utilisateur (#354).
	    Ce tableau compte TOUTES les vues ; celui des utilisateurs n'en retient que
	    les attribuables. Deux nombres côte à côte sur un même écran engagent une
	    promesse de cohérence : quand ils diffèrent, l'écran doit le dire — c'est
	    plus important que la cause. */
	export let vuesNonAttribuees = 0;
	/** Année et Total : `uniques` additionne les utilisateurs de chaque JOUR — au-delà de
	    30 jours, rien ne garde qui a lu quelle page. La colonne garde son nombre et dit
	    ce qu'il compte ; « Utilisateurs » reste aux vues qui comptent des personnes (#4263). */
	export let cumul = false;

	$: aideCumul = $t(
		'Une personne compte une fois par jour où elle a ouvert la page, et ces jours s’additionnent : venue dix jours, elle compte pour dix.',
	);

	//  Calculé UNE fois. Il l'était à l'intérieur de la boucle, donc recalculé
	//  pour chaque ligne : sans effet visible, mais quadratique.
	$: totalVues = pages.reduce((s, p) => s + p.total, 0);
	//  Le `|| 1` protège la division, jamais l'affichage : un total de 0 doit
	//  s'afficher 0, pas 1 (`standards/04` : ne pas présenter une valeur de repli
	//  comme une mesure).
	$: diviseur = totalVues || 1;
	//  La colonne « Accès » (14/11/2026) n'apparaît que si la période en a PLUSIEURS :
	//  « Site web » sur chaque ligne ne dirait rien.
	const accesDe = (p: PageTelemetrie) =>
		(p.canaux ?? []).map((c) => `${c.libelle}\u00a0${fmtNombre(c.vues)}`).join(SEPARATEUR.point);
	$: plusieursCanaux = new Set(pages.flatMap((p) => (p.canaux ?? []).map((c) => c.canal))).size > 1;
</script>

{#if pages.length > 0}
	<PanneauTelemetrie titre={$t('🏆 Top pages')} niveau="bloc">
		<div class="table-wrap">
			<table class="table">
				<thead>
					<tr>
						<th>{$t('Page')}</th>
						<th class="num">{$t('Vues')}</th>
						<th class="num">
							{#if cumul}
								<Infobulle libelle={$t('Utilisateurs cumulés')} titre={aideCumul}>
									<span class="terme">{$t('Utilisateurs cumulés')}</span>
									<svelte:fragment slot="bulle">{aideCumul}</svelte:fragment>
								</Infobulle>
							{:else}
								{$t('Utilisateurs')}
							{/if}
						</th>
						<th class="num">%</th>
						{#if plusieursCanaux}<th>{$t('Accès')}</th>{/if}
					</tr>
				</thead>
				<tbody>
					{#each pages as p (p.page)}
						<tr>
							<td><code class="chemin">{p.page}</code></td>
							<td class="num-fort">{fmtNombre(p.total)}</td>
							<td class="num-attenue">{fmtNombre(p.uniques)}</td>
							<td class="num-attenue">{fmtPartEnPourcent(p.total, diviseur, 1)}</td>
							{#if plusieursCanaux}
								<td class="acces">{accesDe(p)}</td>
							{/if}
						</tr>
					{/each}
				</tbody>
				<tfoot>
					<tr class="total">
						<td>
							{$t('Total')}{SEPARATEUR.tiret}{$tn('{n} page', '{n} pages', pages.length, {
								n: fmtNombre(pages.length),
							})}
						</td>
						<td class="num">{fmtNombre(totalVues)}</td>
						<td class="num-attenue">
							<!--  Additionner la colonne serait FAUX : un même utilisateur compte
						      dans chaque page qu'il a vue, et la somme dirait « 17 personnes »
						      là où il n'y en a qu'une. Le nombre réel d'utilisateurs distincts
						      est celui de l'indicateur en tête d'écran. -->
							<span
								title={cumul
									? aideCumul
									: $t(
											"La somme des utilisateurs par page compterait plusieurs fois la même personne. Le nombre d'utilisateurs distincts est donné par l'indicateur « Utilisateurs » en haut de cette page.",
										)}
							>
								—
							</span>
						</td>
						<td class="num-attenue">
							{fmtPartEnPourcent(totalVues, totalVues, 1)}
						</td>
						{#if plusieursCanaux}<td></td>{/if}
					</tr>
				</tfoot>
			</table>
		</div>
		<svelte:fragment slot="pied">
			{#if vuesNonAttribuees > 0}
				<p>
					<PhraseBalisee
						phrase={$tn(
							'Dont {nombre} vue non rattachée à un utilisateur',
							'Dont {nombre} vues non rattachées à un utilisateur',
							vuesNonAttribuees,
						)}
						gras={{ nombre: fmtNombre(vuesNonAttribuees) }}
					/>{SEPARATEUR.tiret}{$tn(
						"enregistrée avant l'ouverture de la session ou après son expiration. C'est ce qui explique l'écart avec le tableau « Utilisateurs les plus actifs ».",
						"enregistrées avant l'ouverture de la session ou après son expiration. C'est ce qui explique l'écart avec le tableau « Utilisateurs les plus actifs ».",
						vuesNonAttribuees,
					)}
				</p>
			{/if}
			<p>
				{$t(
					'Les pourcentages se rapportent aux vues des pages listées ci-dessus, pas au total du site.',
				)}
			</p>
		</svelte:fragment>
	</PanneauTelemetrie>
{/if}

<style>
	tfoot tr.total > td {
		border-top: 2px solid var(--color-border);
		font-weight: 700;
		padding-top: 0.5rem;
	}
	.num {
		text-align: right;
	}
	/*  Le souligné pointillé dit qu'un mot s'explique — au doigt, rien d'autre ne le dirait. */
	.terme {
		font-weight: 600;
		text-decoration: underline dotted;
		text-underline-offset: 0.2em;
	}
	.chemin {
		font-size: var(--fs-md);
	}
	.num-fort {
		text-align: right;
		font-weight: 600;
	}
	.num-attenue {
		text-align: right;
		color: var(--color-text-muted);
	}
	.acces {
		color: var(--color-text-muted);
	}
</style>

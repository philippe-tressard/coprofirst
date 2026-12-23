<!--
  Admin › Copropriété › Lots — **le plan de la résidence** (#3930, spec `plan-des-lots.md`).

  Situer la résidence se fait en deux temps, chacun à la demande :
  1. « Situer la résidence » : le serveur géocode l'adresse de la copropriété et rend les
     parcelles autour. Aucune règle ne désigne sûrement celle de la résidence (le point tombe
     sur la chaussée, à quelques mètres de plusieurs) : la plus grande des proches est cochée,
     le gestionnaire du site corrige ;
  2. « Lire les bâtiments » : les bâtiments de la BD TOPO qui tombent dans les parcelles
     cochées deviennent les contours du plan.

  Puis chaque contour se rattache à un bâtiment de la base (une annexe reste sans rattachement),
  et le plan se tourne jusqu'à ce que la rue soit là où on l'attend. Tout se calcule dans l'API ;
  l'écran trace ce qu'elle sert. La résidence située, ses niveaux se dessinent dessous
  (`AtelierNiveaux`, #3931).
-->
<script lang="ts">
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { plan as planApi, type CandidatsPlan } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { formesDesCandidats, formesDuPlan, planLuAuMontage } from '#lib/plan-lots.ts';
	import { fmtNombre, nombreOuNull } from '#lib/utils.ts';
	import DessinPlan from './DessinPlan.svelte';

	let candidats: CandidatsPlan | null = null;
	let cochees = new Set<string>();
	let enCours = false;

	const lu = planLuAuMontage($t('Impossible de lire le plan de la résidence'));
	$: plan = $lu.plan;

	async function geste(action: () => Promise<void>) {
		enCours = true;
		try {
			await action();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enCours = false;
		}
	}

	const chercherParcelles = () =>
		geste(async () => {
			candidats = await planApi.parcelles();
			cochees = new Set(candidats.parcelles.filter((p) => p.proposee).map((p) => p.idu));
		});

	const lireBatiments = () =>
		geste(async () => {
			const situe = await planApi.situer([...cochees]);
			lu.ecrire(situe);
			candidats = null;
			toast('success', $t('{n} contours lus', { n: fmtNombre(situe.contours.length) }));
		});

	const tourner = (delta: number) =>
		geste(async () => {
			if (plan) lu.ecrire(await planApi.tourner(plan.angle + delta));
		});

	const rattacher = (contourId: number, valeur: string) =>
		geste(async () => {
			lu.ecrire(await planApi.rattacher(contourId, nombreOuNull(valeur)));
		});

	function cocher(idu: string, oui: boolean) {
		const suivant = new Set(cochees);
		if (oui) suivant.add(idu);
		else suivant.delete(idu);
		cochees = suivant;
	}

	$: formesCandidats = formesDesCandidats(candidats, cochees);
	/** Le contour de la ligne qui a le focus (ou la souris), surligné sur le dessin. */
	let surligne: number | null = null;
	$: formesPlan = formesDuPlan(plan, true, surligne);
</script>

<section class="card config-section">
	<div class="config-section-entete">
		<div>
			<h2 class="config-section-title">
				<Icon name="pin" size={17} />{$t('Plan de la résidence')}
			</h2>
			<p class="config-section-intro muted">
				{$t(
					'Le contour des bâtiments, lu dans le cadastre et la BD TOPO de l’IGN à partir de l’adresse de la copropriété. Seule l’adresse part, et seule la géométrie est gardée.',
				)}
			</p>
		</div>
		<button
			class="btn btn-outline btn-sm"
			on:click={chercherParcelles}
			disabled={enCours}
			aria-busy={enCours && !candidats}
		>
			<IconeAction icone="search" />
			{plan?.situe ? $t('Situer à nouveau') : $t('Situer la résidence')}
		</button>
	</div>

	<EtatListe
		chargement={$lu.chargement}
		erreur={$lu.erreur}
		titreErreur={$t('Impossible d’afficher le plan')}
	>
		{#if candidats}
			<p>
				{$t('Adresse reconnue : {adresse}. Cochez la ou les parcelles de la résidence.', {
					adresse: candidats.adresse_lue,
				})}
			</p>
			<div class="deux-colonnes">
				<DessinPlan
					largeur={candidats.largeur}
					hauteur={candidats.hauteur}
					formes={formesCandidats}
					repere={candidats.adresse}
					source={candidats.source}
					description={$t('Les parcelles autour de l’adresse ; le point marque l’adresse.')}
				/>
				<fieldset class="parcelles">
					<legend class="libelle-groupe">{$t('Parcelles')}</legend>
					{#each candidats.parcelles as p (p.idu)}
						<label class="case">
							<input
								type="checkbox"
								checked={cochees.has(p.idu)}
								on:change={(e) => cocher(p.idu, e.currentTarget.checked)}
							/>
							{$t('{parcelle} — {surface} m², à {distance} m', {
								parcelle: p.libelle,
								surface: fmtNombre(p.contenance),
								distance: fmtNombre(p.distance),
							})}
						</label>
					{/each}
					<div class="gestes">
						<button
							class="btn btn-primary btn-sm"
							on:click={lireBatiments}
							disabled={enCours || cochees.size === 0}
							aria-busy={enCours}
						>
							{$t('Lire les bâtiments')}
						</button>
						<button
							class="btn btn-outline btn-sm"
							on:click={() => (candidats = null)}
							disabled={enCours}
						>
							{$t('Annuler')}
						</button>
					</div>
				</fieldset>
			</div>
		{:else if plan?.situe}
			<div class="deux-colonnes">
				<DessinPlan
					largeur={plan.largeur}
					hauteur={plan.hauteur}
					formes={formesPlan}
					source={plan.source}
					description={$t('Le contour des bâtiments de la résidence, à l’échelle.')}
				/>
				<div>
					<div class="rotation" role="group" aria-label={$t('Tourner le plan')}>
						<button class="btn btn-outline btn-sm" on:click={() => tourner(-90)} disabled={enCours}>
							{$t('↺ quart de tour')}
						</button>
						<button
							class="btn btn-outline btn-sm"
							on:click={() => tourner(-5)}
							disabled={enCours}
							aria-label={$t('Tourner de 5° à gauche')}
						>
							−5°
						</button>
						<button
							class="btn btn-outline btn-sm"
							on:click={() => tourner(5)}
							disabled={enCours}
							aria-label={$t('Tourner de 5° à droite')}
						>
							+5°
						</button>
						<button class="btn btn-outline btn-sm" on:click={() => tourner(90)} disabled={enCours}>
							{$t('↻ quart de tour')}
						</button>
					</div>
					<ul class="contours">
						{#each plan.contours as c (c.id)}
							<li
								class="field"
								on:focusin={() => (surligne = c.id)}
								on:focusout={() => (surligne = null)}
								on:mouseenter={() => (surligne = c.id)}
								on:mouseleave={() => (surligne = null)}
							>
								<label for="contour-{c.id}">
									{$t('Contour {n} — {surface} m² au sol', {
										n: fmtNombre(c.rang),
										surface: fmtNombre(Math.round(c.surface)),
									})}
								</label>
								<select
									id="contour-{c.id}"
									value={c.batiment_id ?? ''}
									disabled={enCours}
									on:change={(e) => rattacher(c.id, e.currentTarget.value)}
								>
									<option value="">{$t('Sans bâtiment')}</option>
									{#each plan.batiments as b (b.id)}
										<option value={b.id}>{b.libelle}</option>
									{/each}
								</select>
							</li>
						{/each}
					</ul>
				</div>
			</div>
		{:else}
			<p class="muted">
				{$t(
					'La résidence n’est pas encore située. Le service « Plan des lots : contours du cadastre » s’active dans Admin › Services.',
				)}
			</p>
		{/if}
	</EtatListe>
</section>

{#if plan?.situe}
	<ChargementDiffere charger={() => import('./AtelierNiveaux.svelte')}>
		{#snippet contenu(AtelierNiveaux)}
			<AtelierNiveaux batiments={plan.batiments} />
		{/snippet}
	</ChargementDiffere>
{/if}

<style>
	.deux-colonnes {
		display: grid;
		grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
		gap: 1rem;
		align-items: start;
	}
	/*  La liste des contours est longue (une annexe par abri) : elle défile dans son cadre,
	    à hauteur du dessin, qui reste à l'écran et montre le contour surligné. Un élément
	    collant n'y tiendrait pas : `.app-shell` coupe le débordement horizontal. */
	@media (min-width: 768px) {
		.contours {
			max-height: 60vh;
			overflow-y: auto;
			padding-right: 0.5rem;
		}
	}
	@media (max-width: 767px) {
		.deux-colonnes {
			grid-template-columns: minmax(0, 1fr);
		}
	}
	.parcelles {
		border: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
		align-items: flex-start;
	}
	.gestes,
	.rotation {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		margin-bottom: 0.8rem;
	}
	.contours {
		list-style: none;
		margin: 0;
		padding: 0;
	}
</style>

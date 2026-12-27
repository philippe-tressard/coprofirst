<!--
  Admin › Copropriété › LOTS — le patrimoine selon le règlement (#2216).

  Ce qu'aucun écran ne montrait : ce qui dessert chaque lot, ses périmètres, et ce
  qui ne tombe pas juste (les CONSTATS, en tête). La liste vient de
  `/lots/admin/tous`, qui rend déjà la désignation ; les constats, la
  re-dérivation et les périmètres manuels de `routers/lots_admin.py`.

  - Un lot ne se CRÉE pas ici : il naît d'un acte, il entre par l'import.
  - Un périmètre DÉRIVÉ se recalcule (« Recalculer les périmètres »), il ne se
    retire pas ; un périmètre POSÉ À LA MAIN survit au recalcul et se retire.
  - Un seul lot déplié à la fois (`#lib/accordeon`).
  - La porte ou la place se corrige sur la ligne dépliée (#3860) : l'import la
    réécrit depuis son fichier. L'étage aussi (#4217) : l'import ne le réécrit que si son
    fichier donne un niveau. Le nom courant s'y saisit (#3959), et un import le garde.
  - Les clés de charges telles que le syndic les appelle : `ReglageDesCles` (#2252).
  - Le plan de la résidence, situé par le cadastre et l'IGN : `SituerResidence` (#3930).
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import Badge from '#lib/components/Badge.svelte';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ConstatsLots from '#lib/components/ConstatsLots.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import ReglageDesCles from '#lib/components/ReglageDesCles.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import SituerResidence from '#lib/components/plan-lots/SituerResidence.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import {
		lots as lotsApi,
		lotsAdmin,
		perimetres as perimetresApi,
		type ConstatPatrimoine,
		type MonLot,
		type RelationLotPerimetre,
	} from '#lib/api/index.ts';
	import { basculer } from '#lib/accordeon.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import type { Perimetre } from '#lib/perimetres/index.ts';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { ETAGE_MAX, ETAGE_MIN, fusionnerParId, nombreOuNull } from '#lib/utils.ts';

	let lots: MonLot[] = [];
	let constats: ConstatPatrimoine[] = [];
	let arbre: Perimetre[] = [];
	let chargement = true;
	let erreur = '';
	let recherche = '';
	let nature = '';
	let deplie: number | null = null;
	let recalcul = false;
	/** La saisie d'un périmètre manuel, pour le lot déplié. */
	let ajoutPerimetre = '';
	let ajoutRelation: string = 'desservi_par';
	let ajout = false;
	type Champ = 'nom' | 'porte' | 'etage';
	/** Le champ de quel lot s'enregistre. */
	let enCours: { champ: Champ; id: number } | null = null;
	$: occupe = (champ: Champ, id: number) => enCours?.champ === champ && enCours.id === id;

	let OPTIONS_RELATION: { val: string; label: string }[];
	$: OPTIONS_RELATION = [
		{ val: 'desservi_par', label: $t('Desservi par') },
		{ val: 'situe_dans', label: $t('Situé dans') },
	];
	$: RELATIONS = Object.fromEntries(OPTIONS_RELATION.map((o) => [o.val, o.label]));

	async function charger() {
		try {
			[lots, constats, arbre] = await Promise.all([
				lotsApi.tous(),
				lotsAdmin.constats(),
				perimetresApi.list(),
			]);
			erreur = '';
		} catch (e) {
			erreur = messageErreur(e, $t('Impossible de lire les lots'));
		} finally {
			chargement = false;
		}
	}
	onMount(charger);

	async function recalculer() {
		recalcul = true;
		try {
			const { modifies } = await lotsAdmin.rederiver();
			toast(
				'success',
				$t('{n} périmètre(s) recalculé(s) — les périmètres posés à la main restent', {
					n: modifies,
				}),
			);
			await charger();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			recalcul = false;
		}
	}

	/** Enregistre un champ de la ligne dépliée, et reporte ce que l'API rend dans la liste.
	 *  Le lot est relu au retour : deux champs quittés coup sur coup ne s'effacent pas. */
	async function corriger(
		champ: Champ,
		id: number,
		envoi: () => Promise<Partial<MonLot>>,
		succes: string,
	) {
		enCours = { champ, id };
		try {
			const rendu = await envoi();
			lots = fusionnerParId(lots, id, rendu);
			toast('success', succes);
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enCours = null;
		}
	}

	const corrigerPorte = (lot: MonLot, saisie: string) =>
		corriger(
			'porte',
			lot.id,
			() => lotsAdmin.corrigerPorte(lot.id, saisie),
			$t('Porte ou place du lot {numero} enregistrée', { numero: lot.numero }),
		);

	const nommer = (lot: MonLot, saisie: string) =>
		corriger(
			'nom',
			lot.id,
			() => lotsAdmin.nommer(lot.id, saisie),
			$t('Nom courant du lot {numero} enregistré', { numero: lot.numero }),
		);

	/** L'étage (#4217). Un champ numérique illisible (« - ») se lit vide : l'envoyer
	 *  effacerait l'étage, d'où le contrôle du navigateur d'abord. */
	function corrigerEtage(lot: MonLot, saisie: HTMLInputElement) {
		if (!saisie.checkValidity()) {
			toast(
				'error',
				$t('Étage attendu : un nombre entier, de {min} à {max}.', {
					min: ETAGE_MIN,
					max: ETAGE_MAX,
				}),
			);
			return;
		}
		return corriger(
			'etage',
			lot.id,
			() => lotsAdmin.corrigerEtage(lot.id, nombreOuNull(saisie.value)),
			$t('Étage du lot {numero} enregistré', { numero: lot.numero }),
		);
	}

	function idDuCode(code: string): number | undefined {
		return arbre.find((p) => p.code === code)?.id;
	}

	async function poser(lot: MonLot) {
		const id = Number(ajoutPerimetre);
		if (!id) return;
		ajout = true;
		try {
			await lotsAdmin.poserPerimetre(lot.id, id, ajoutRelation as RelationLotPerimetre);
			ajoutPerimetre = '';
			await charger();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			ajout = false;
		}
	}

	async function retirer(lot: MonLot, code: string, relation: string) {
		const id = idDuCode(code);
		if (!id) return;
		try {
			await lotsAdmin.retirerPerimetre(lot.id, id, relation as RelationLotPerimetre);
			await charger();
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}

	//  Le libellé d'une nature est SERVI avec chaque lot (`libelle_nature`, #2507) :
	//  la pastille prend celui du premier lot qui la porte. Un box est un parking au règlement,
	//  mais il se nomme et se cherche comme un box (#4022).
	const filtreDe = (l: MonLot) => (l.box ? 'box' : l.nature);
	$: natures = [
		...new Map(lots.filter((l) => l.nature).map((l) => [filtreDe(l), l.libelle_nature])),
	]
		.sort(([a], [b]) => String(a).localeCompare(String(b)))
		.map(([n, label]) => ({ val: String(n), label }));
	$: affiches = lots
		.filter((l) => !nature || filtreDe(l) === nature)
		.filter((l) =>
			contientTousLesMots([l.nom_du_lot, l.numero_usage, l.batiment_situation], recherche),
		)
		.sort((a, b) => a.numero.localeCompare(b.numero, 'fr', { numeric: true }));
	$: selectionnables = arbre.filter((p) => p.actif && p.selectionnable !== false);

	function desservi(l: MonLot): string {
		return (
			l.perimetres
				.filter((p) => p.relation === 'desservi_par')
				.map((p) => p.libelle)
				.join(', ') || '—'
		);
	}
</script>

<section class="card config-section">
	<div class="config-section-entete">
		<div>
			<h2 class="config-section-title"><Icon name="shield-check" size={17} />{$t('Constats')}</h2>
			<p class="config-section-intro muted">
				{$t(
					'Ce qui ne tombe pas juste dans le patrimoine : un lot sans propriétaire, une place sans circulation, une clé de charges dont la somme diffère de son dénominateur…',
				)}
			</p>
		</div>
		<button
			class="btn btn-outline btn-sm"
			on:click={recalculer}
			disabled={recalcul}
			aria-busy={recalcul}
		>
			<IconeAction icone="refresh-cw" />
			{recalcul ? $t('Recalcul…') : $t('Recalculer les périmètres')}
		</button>
	</div>
	<ConstatsLots {constats} videTexte={$t('Aucun constat : le patrimoine tombe juste.')} />
</section>

<ReglageDesCles />

<SituerResidence />

<ReglagesListe>
	<ChampRecherche
		id="lots-recherche"
		bind:valeur={recherche}
		placeholder={$t('N° de lot, nom courant, porte ou place, bâtiment…')}
		dans={$t('n° de lot, nom courant, n° de porte ou de place, et bâtiment')}
	/>
	{#if natures.length > 1}
		<ChoixPastilles
			options={natures}
			bind:valeur={nature}
			tous={$t('Toutes')}
			compte={affiches.length}
			libelle={$t('Nature')}
			libelleDevant
		/>
	{/if}
</ReglagesListe>

<EtatListe {chargement} {erreur} titreErreur={$t('Impossible d’afficher les lots')}>
	{#if affiches.length === 0}
		<p class="muted">{$t('Aucun lot pour cette recherche.')}</p>
	{:else}
		<div class="card carte-lots">
			<table class="table imp-table-dense">
				<thead>
					<tr>
						<th>{$t('Lot')}</th><th>{$t('Bât.')}</th><th>{$t('Nature')}</th><th>
							{$t('Porte ou place')}
						</th><th>{$t('Étage')}</th>
						<th>{$t('Desservi par')}</th><th><span class="sr-only">{$t('Détail')}</span></th>
					</tr>
				</thead>
				<tbody>
					{#each affiches as l (l.id)}
						<tr>
							<td class="nom-lot">{l.nom_du_lot}</td>
							<td>{l.batiment_situation ?? '—'}</td>
							<td>
								{l.libelle_nature}
							</td>
							<td>{l.numero_usage ?? '—'}</td>
							<td>{l.etage_libelle_complet || '—'}</td>
							<td>{desservi(l)}</td>
							<td>
								<button
									class="btn-icon"
									aria-expanded={deplie === l.id}
									aria-label={$t('Périmètres du lot {numero}', { numero: l.numero })}
									title={$t('Périmètres du lot')}
									on:click={() => (deplie = basculer(deplie, l.id))}
								>
									<IconeAction icone="chevron-down" />
								</button>
							</td>
						</tr>
						{#if deplie === l.id}
							<tr>
								<td colspan="7">
									<div class="carte-corps">
										<div class="field porte saisie-au-doigt">
											<label for="lot-nom-{l.id}">{$t('Nom courant')}</label>
											<input
												id="lot-nom-{l.id}"
												type="text"
												maxlength="60"
												value={l.nom_courant ?? ''}
												disabled={occupe('nom', l.id)}
												aria-describedby="lot-nom-aide-{l.id}"
												on:change={(e) => nommer(l, e.currentTarget.value)}
											/>
											<p class="aide" id="lot-nom-aide-{l.id}">
												{$t(
													'Le nom que les résidents emploient, affiché avec le numéro du lot. Enregistré en quittant le champ ; un import de l’état descriptif le garde.',
												)}
											</p>
											{#if l.designation_reglement}
												<p class="aide">
													{$t('Désignation du règlement : {designation}', {
														designation: l.designation_reglement,
													})}
												</p>
											{/if}
										</div>
										<div class="field porte saisie-au-doigt">
											<label for="lot-porte-{l.id}">{$t('Porte ou place')}</label>
											<input
												id="lot-porte-{l.id}"
												type="text"
												value={l.numero_usage ?? ''}
												disabled={occupe('porte', l.id)}
												aria-describedby="lot-porte-aide-{l.id}"
												on:change={(e) => corrigerPorte(l, e.currentTarget.value)}
											/>
											<p class="aide" id="lot-porte-aide-{l.id}">
												{$t(
													'Enregistrée en quittant le champ. Un prochain import de l’état descriptif la réécrit depuis son fichier : corrigez-le aussi.',
												)}
											</p>
										</div>
										<div class="field porte saisie-au-doigt">
											<label for="lot-etage-{l.id}">{$t('Étage')}</label>
											<input
												id="lot-etage-{l.id}"
												type="number"
												step="1"
												min={ETAGE_MIN}
												max={ETAGE_MAX}
												value={l.etage ?? ''}
												disabled={occupe('etage', l.id)}
												aria-describedby="lot-etage-aide-{l.id}"
												on:change={(e) => corrigerEtage(l, e.currentTarget)}
											/>
											<p class="aide" id="lot-etage-aide-{l.id}">
												{$t(
													'0 = rez-de-chaussée, -1 = premier sous-sol ; vide, l’étage n’est pas connu. Enregistré en quittant le champ. Un prochain import de l’état descriptif le réécrit si son fichier donne un niveau.',
												)}
											</p>
										</div>
										<ul class="perimetres">
											{#each l.perimetres as p (p.code + p.relation)}
												<li>
													<span class="relation">{RELATIONS[p.relation] ?? p.relation}</span>
													<span>{p.libelle}</span>
													<Badge teinte={p.derive ? 'badge-gray' : 'badge-blue'} compact>
														{p.derive ? $t('dérivé') : $t('posé à la main')}
													</Badge>
													{#if !p.derive}
														<button
															class="btn-icon-danger"
															aria-label={$t('Retirer {libelle}', { libelle: p.libelle })}
															title={$t('Retirer')}
															on:click={() => retirer(l, p.code, p.relation)}
														>
															<IconeAction icone="x" />
														</button>
													{/if}
												</li>
											{:else}
												<li class="muted">{$t('Aucun périmètre : recalculer les périmètres.')}</li>
											{/each}
										</ul>
										{#if l.quotes_parts?.length}
											<p class="aide">
												{$t('Tantièmes :')}
												{l.quotes_parts
													.map((q) => `${q.libelle} ${q.numerateur}/${q.denominateur}`)
													.join(SEPARATEUR.point)}
											</p>
										{/if}
										<div class="ajout">
											<label class="field">
												{$t('Périmètre à poser')}
												<select bind:value={ajoutPerimetre}>
													<option value="">—</option>
													{#each selectionnables as p (p.id)}
														<option value={String(p.id)}>{p.libelle}</option>
													{/each}
												</select>
											</label>
											<ChoixPastilles
												options={OPTIONS_RELATION}
												bind:valeur={ajoutRelation}
												tous={false}
												radio="relation-{l.id}"
												libelle={$t('Relation')}
												libelleVisible
												defilante={false}
											/>
											<button
												class="btn btn-primary btn-sm"
												on:click={() => poser(l)}
												disabled={!ajoutPerimetre || ajout}
												aria-busy={ajout}
											>
												<IconeAction icone="plus" />
												{$t('Poser')}
											</button>
										</div>
									</div>
								</td>
							</tr>
						{/if}
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</EtatListe>

<style>
	/* Bloc conteneur du `.sr-only` de l'en-tête, qui sortirait sinon (#2437, `normes.css`). */
	.carte-lots {
		overflow-x: auto;
		position: relative;
		container-type: inline-size;
	}
	/* Sur un téléphone, le tableau défile et son chevron est à droite : le détail déplié
	   reste à la largeur de l'écran, sinon on n'y lit que des moitiés de champs (#4217). */
	.carte-corps {
		position: sticky;
		left: 0;
		width: min(100%, 100cqi);
		white-space: normal; /* les cellules du tableau l'interdisent sur mobile */
	}
	.nom-lot {
		font-weight: 600;
		overflow-wrap: anywhere;
	}
	.porte {
		margin-bottom: 0.75rem;
	}
	.perimetres {
		list-style: none;
		margin: 0 0 0.75rem;
		padding: 0;
		display: grid;
		gap: 0.4rem;
	}
	.perimetres li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
	}
	.relation {
		color: var(--color-text-muted);
		min-width: 7rem;
	}
	.ajout {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 0.75rem;
	}
</style>

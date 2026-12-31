<!--
  Le CARNET D'ENTRETIEN — ce qui a été entretenu, réparé et contrôlé, et ce qui
  ne l'a pas été.

  Obligatoire depuis le décret n° 2001-477. Il n'existait nulle part, alors qu'il
  était déjà écrit en morceaux : contrats, interventions du calendrier, tickets
  clos. Le serveur les rassemble (`app/utils/carnet_entretien.py`) ; cet écran ne
  fait que les ranger.

  🔴 RÉSERVÉ aux copropriétaires, au conseil syndical et à l'admin (arbitré le
  10/09/2026). L'onglet est masqué aux locataires ET la route est refusée —
  masquer répond à ce qui s'affiche, refuser à ce qui s'atteint. Le droit est
  tenu par `require_proprietaire` côté serveur : cet écran ne fait que s'y
  conformer, il ne le décide pas.

  ⚠️ Le regroupement par ÉQUIPEMENT est le point de l'écran, pas une commodité de
  tri : c'est lui qui fait apparaître les trous. Une chaudière dont la dernière
  ligne date de trois ans se voit parce que ses voisines en ont de récentes —
  dans une liste chronologique, elle serait simplement plus bas.

  🗂️ Les entrées sont des CARTES au standard de la page Affaires (10/10/2026) :
  la gouttière porte la date et l'ORIGINE (contrat, intervention, affaire), les
  filtres vivent dans la grille des réglages (`ReglagesListe`).

  📁 Un bandeau par équipement, pliés à l'arrivée (arbitrage n° 140). Plié, chacun dit son
  nombre d'entrées, la date de la plus récente et ses visites en retard : un équipement que
  personne n'a visité depuis trois ans se voit donc toujours d'un coup d'œil.
-->
<script lang="ts">
	import type { ClasseGouttiere } from '#lib/gouttiere.ts';
	import { onMount } from 'svelte';
	import CarteListe from '#lib/components/CarteListe.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import {
		carnet as carnetApi,
		type Carnet,
		type EntreeCarnet,
		type GroupeCarnet,
	} from '#lib/api/index.ts';
	import FiltrePerimetre from './FiltrePerimetre.svelte';
	import ChoixPastilles from './ChoixPastilles.svelte';
	import ReglagesListe from './ReglagesListe.svelte';
	import EnteteCarte from './EnteteCarte.svelte';
	import ApercuCarte from './ApercuCarte.svelte';
	import IconeAction from './IconeAction.svelte';
	import LienAction from './LienAction.svelte';
	import { NATURES } from '#lib/tickets.ts';
	import PiedCarte from './PiedCarte.svelte';
	import BadgePerimetre from './BadgePerimetre.svelte';
	import { essayer } from '#lib/chargement.ts';
	import EtatListe from './EtatListe.svelte';
	import SyntheseAffaire from './SyntheseAffaire.svelte';
	import SectionRepliee from './SectionRepliee.svelte';
	import { basculer, ouvertOuSeul, rouvertParUneAutreListe } from '#lib/accordeon.ts';
	import { fmtDate } from '#lib/date.ts';
	import { estModerateur } from '#lib/stores/auth.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	let donnees: Carnet | null = null;
	let erreur = '';
	let chargement = true;
	/**  Un CODE de périmètre (`'bat:3'`, `'parking'`), jamais un identifiant de
	 *   bâtiment : c'est ce qui permet de filtrer sur un espace qui n'en a pas. */
	let perimetreChoisi: string | null = null;

	//  📅 Le filtre par ANNÉE (24/09/2026), les années proposées et le
	//  regroupement par équipement sont SERVIS (`utils/carnet_affichage`, #2505) :
	//  l'app iOS les lit aussi. Choisir une année redemande le carnet — les
	//  contrats en vigueur y restent (décret n° 2001-477, art. 3 et 4).
	let anneeChoisie = '';

	async function charger() {
		chargement = true;
		[donnees, erreur] = await essayer<Carnet | null>(
			carnetApi.lire(perimetreChoisi, anneeChoisie),
			null,
		);
		chargement = false;
	}

	onMount(charger);

	//  Une autre année choisie : le carnet se redemande. La première lecture est
	//  celle de `onMount` — les deux valent `''` jusqu'au premier choix.
	let anneeChargee = '';
	$: if (anneeChoisie !== anneeChargee) {
		anneeChargee = anneeChoisie;
		charger();
	}

	//  Les années ne dépendent pas de celle qui est choisie : le serveur les
	//  calcule sur tout le carnet du périmètre.
	$: annees = (donnees?.annees ?? []).map((a) => ({ val: a, label: a }));
	$: entreesVues = donnees?.entrees ?? [];
	//  Les groupes arrivent rangés : le plus récent d'abord, chacun du fait le plus
	//  récent au plus ancien — ce qui a bougé se lit en premier.
	$: groupes = donnees?.groupes ?? [];

	/**  Le libellé d'un équipement, tel que le serveur l'a servi avec son groupe :
	 *   l'encart des alertes nomme l'équipement de chaque entrée. */
	$: libellesDesGroupes = new Map(groupes.map((g) => [g.equipement, g.equipement_libelle]));

	/**  Les entrées en alerte — l'encart les NOMME : un compte sans les noms oblige à
	 *   chercher dans la liste ce que l'encart vient d'annoncer. */
	$: enAlerte = (donnees?.entrees ?? []).filter((e) => e.alerte);
	$: enRetard = enAlerte.length;

	/**  🧾 La ligne d'une affaire qui a une synthèse VALIDÉE se déplie (#1643) :
	 *   la synthèse, puis le lien vers l'affaire. Une seule ouverte à la fois. */
	let ouverte: string | null = null;

	/**  📁 Le bandeau déplié. Un groupe sans équipement a `null` pour code, et `null` dit ici
	 *   « replié à la main » : la clé est donc `''` pour lui. */
	let choix: string | null | undefined = undefined;
	const cleDe = (g: GroupeCarnet) => g.equipement ?? '';
	const autreListe = rouvertParUneAutreListe(
		() => choix,
		(c) => (choix = c),
	);
	$: autreListe(perimetreChoisi, anneeChoisie);
	$: groupeOuvert = ouvertOuSeul(groupes, choix, (g, cle) => cleDe(g) === cle);
	const plier = (g: GroupeCarnet) =>
		(choix = basculer(groupeOuvert ? cleDe(groupeOuvert) : null, cleDe(g)));

	/** La plus récente entrée PASSÉE : les entrées arrivent rangées, un contrat à venir en tête. */
	const derniere = (g: GroupeCarnet) => g.entrees.find((e) => !e.a_venir)?.date;
	const retards = (g: GroupeCarnet) => g.entrees.filter((e) => e.alerte).length;

	/**  Un contrat se lit chez les prestataires, que seul le CS voit : pour un
	 *   copropriétaire le lien mènerait à une page refusée. Il lit le nom, sans lien. */
	const lienOuvert = (e: EntreeCarnet, cs: boolean) =>
		e.origine === 'contrat' && !cs ? '' : e.lien;

	/**  Ce que chaque ORIGINE d'une entrée donne à sa carte — UNE table, une
	 *   entrée par origine (`lint:tables-statuts`) :
	 *   - `classe` : ce que la gouttière écrit, ce qui classe l'entrée. L'affaire
	 *     reprend la nature « Affaire » de la page Affaires (`NATURES`) : même
	 *     pictogramme, même abréviation, une seule écriture ;
	 *   - `vers` : « le contrat », « l'intervention », « l'affaire » — le nom du
	 *     lien de la carte.
	 *   Libellé et lien suivent la langue (#3300) : la table se recalcule avec elle. */
	const affaire = NATURES.find((n) => n.val === 'activite');
	let ORIGINES: Record<EntreeCarnet['origine'], { classe: ClasseGouttiere | null; vers: string }>;
	$: ORIGINES = {
		contrat: {
			classe: { icone: 'file-text', libelle: $t('Contrat'), abrege: 'CONTRAT' },
			vers: $t('le contrat'),
		},
		intervention: {
			classe: { icone: 'hard-hat', libelle: $t('Intervention'), abrege: 'INTERV.' },
			vers: $t("l'intervention"),
		},
		affaire: {
			classe: affaire
				? { icone: affaire.icone, libelle: $t(affaire.libelle), abrege: $t(affaire.abrege) }
				: null,
			vers: $t('le dossier'),
		},
	};
</script>

<div class="carnet">
	<p class="aide">
		{$t(
			"Ce que la copropriété a fait entretenir, réparer et contrôler. Il est constitué automatiquement à partir des contrats, des entretiens terminés et des dossiers résolus du bâti, rangés sous l'équipement que le conseil syndical désigne",
		)}{SEPARATEUR.tiret}{$t(
			"rien n'y est saisi à la main. Une question ou une nuisance n'y figure pas.",
		)}
	</p>

	<!--  Le filtre est le composant STANDARD : il prend ses pastilles dans
	      l'arborescence administrée, donc un périmètre créé demain y apparaît
	      sans qu'on touche à cet écran. Les deux rangées tiennent dans la
	      grille des réglages, libellés alignés sur la gouttière des cartes. -->
	<ReglagesListe>
		<FiltrePerimetre
			libelleDevant
			bind:choisi={perimetreChoisi}
			compte={entreesVues.length}
			on:changer={charger}
		/>
		{#if annees.length > 1}
			<ChoixPastilles
				options={annees}
				bind:valeur={anneeChoisie}
				tous={$t('Toutes')}
				compte={entreesVues.length}
				libelle={$t('Année')}
				libelleDevant
			/>
			<p class="aide">
				{$t('Les contrats en cours restent affichés : ils valent pour chaque année.')}
			</p>
		{/if}
	</ReglagesListe>

	{#if enRetard > 0}
		<!--  L'alerte est en TÊTE parce que c'est ce que le carnet apprend et que
		      rien d'autre ne dit. La date de prochaine visite existe en base depuis
		      toujours ; aucun écran ne la comparait à aujourd'hui. -->
		<EncartAvertissement role="status">
			⚠️ <PhraseBalisee
				phrase={$t("{visites} dont l'échéance est dépassée :")}
				gras={{ visites: $tn('{n} visite attendue', '{n} visites attendues', enRetard) }}
			/>
			<ul class="concernees">
				{#each enAlerte as entree (entree.origine + entree.lien + entree.date)}
					<li>
						{#if lienOuvert(entree, $estModerateur)}
							<a href={entree.lien}>{entree.libelle}</a>
						{:else}
							<strong>{entree.libelle}</strong>
						{/if}
						<span class="concernee-detail">
							({libellesDesGroupes.get(entree.equipement) ??
								''}{SEPARATEUR.point}{entree.perimetre_libelle}){SEPARATEUR.tiret}{entree.alerte}
						</span>
					</li>
				{/each}
			</ul>
		</EncartAvertissement>
	{/if}

	<EtatListe
		{chargement}
		{erreur}
		vide={groupes.length === 0}
		messageVide={$t(
			'Aucun contrat, aucune intervention terminée ni aucun ticket résolu pour ce périmètre.',
		)}
	>
		<div>
			{#each groupes as groupe (cleDe(groupe))}
				{@const date = derniere(groupe)}
				{@const enRetardIci = retards(groupe)}
				<SectionRepliee
					titre={groupe.equipement_libelle}
					niveau={3}
					precision={date ? $t('Le plus récent : {date}', { date: fmtDate(date) }) : ''}
					compte={groupe.entrees.length}
					ouvert={groupeOuvert === groupe}
					surBascule={() => plier(groupe)}
					enSerie
				>
					<svelte:fragment slot="etat">
						{#if enRetardIci}
							<span class="badge badge-orange">
								⚠️ {$tn('{n} visite attendue', '{n} visites attendues', enRetardIci)}
							</span>
						{/if}
					</svelte:fragment>
					<ol class="entrees">
						{#each groupe.entrees as entree (entree.origine + entree.lien + entree.date)}
							<li>
								<!--  Une carte ne se DÉPLIE que si elle a une synthèse validée
								      (#1643) ; sinon le titre reste un texte, et c'est la flèche
								      qui mène à la fiche d'origine. -->
								<CarteListe
									quand={entree.date}
									classe={ORIGINES[entree.origine].classe}
									expanded={ouverte === entree.lien}
									onDeplier={entree.synthese ? () => (ouverte = entree.lien) : null}
								>
									<!--  Un contrat qui n'a pas encore commencé (#2811) : sa date
									      est à venir, et la gouttière le dit sous « Contrat » —
									      la règle est servie (`a_venir`), jamais recalculée ici. -->
									<svelte:fragment slot="gouttiere">
										{#if entree.a_venir}
											<span class="a-venir">{$t('À venir')}</span>
										{/if}
									</svelte:fragment>
									<EnteteCarte
										titre={entree.libelle}
										basculable={!!entree.synthese}
										on:toggle={() => (ouverte = basculer(ouverte, entree.lien))}
									>
										<svelte:fragment slot="actions">
											<LienAction
												href={entree.lien}
												icone="arrow-right"
												titre={$t('Ouvrir')}
												libelle={$t('Ouvrir {vers} : {libelle}', {
													vers: ORIGINES[entree.origine].vers,
													libelle: entree.libelle,
												})}
											/>
											{#if entree.synthese}
												<button
													type="button"
													class="btn-icon"
													aria-expanded={ouverte === entree.lien}
													aria-label={$t('Synthèse du dossier')}
													title={$t('Synthèse du dossier')}
													on:click|stopPropagation={() =>
														(ouverte = basculer(ouverte, entree.lien))}
												>
													<IconeAction icone="receipt" />
												</button>
											{/if}
										</svelte:fragment>
										<!--  Juste sous le titre, les trois lignes de l'aperçu :
										      « Ce qui s'est passé » si une synthèse validée le
										      raconte, sinon la demande (24/10/2026) — le serveur
										      choisit. -->
										<svelte:fragment slot="apercu">
											{#if entree.extrait}
												<ApercuCarte contenu={entree.extrait} dansLigne />
											{/if}
											{#if entree.detail}
												<p class="detail">{entree.detail}</p>
											{/if}
										</svelte:fragment>
										<!--  La dernière ligne est le PIED commun des cartes d'affaire
										      (`PiedCarte`, 24/10/2026) : catégorie en emoji, ce qui
										      ALERTE en capsule teintée, la portée — toujours dite —,
										      puis le n° d'affaire. Son origine est déjà dans la
										      gouttière. -->
										<svelte:fragment slot="tags">
											<PiedCarte
												categorie={entree.categorie}
												libelle={entree.categorie_libelle}
												numero={entree.numero}
											>
												{#if entree.alerte}
													<span class="badge badge-orange">⚠️ {entree.alerte}</span>
												{/if}
												<!--  La portée, toujours dite — servie (#2505). -->
												<BadgePerimetre libelle={entree.perimetre_libelle} />
											</PiedCarte>
										</svelte:fragment>
									</EnteteCarte>
									{#if entree.synthese && ouverte === entree.lien}
										<div
											class="carte-corps pli"
											role="presentation"
											on:click|stopPropagation
											on:keydown|stopPropagation
										>
											<SyntheseAffaire synthese={entree.synthese} />
											<a class="vers-affaire" href={entree.lien}>{$t('Voir le dossier →')}</a>
										</div>
									{/if}
								</CarteListe>
							</li>
						{/each}
					</ol>
				</SectionRepliee>
			{/each}
		</div>
	</EtatListe>
</div>

<style>
	.carnet {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}
	.entrees {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	/*  « À venir » sous le classement de la gouttière, dans sa typographie
	    (petites capitales espacées) mais en gris : un état, pas une nature. */
	.a-venir {
		font-size: var(--fs-2xs);
		font-weight: 700;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		color: var(--color-text-muted);
	}
	/*  Le détail (prestataire, échéance…) dans la typographie de l'aperçu d'une
	    carte aérée : `--fs-md`, interligne 1,5, gris (`EnteteCarte`). */
	.detail {
		margin: 0.3rem 0 0;
		font-size: var(--fs-md);
		line-height: 1.5;
		color: var(--color-text-muted);
	}
	.concernees {
		margin: 0.35rem 0 0;
		padding-left: 1.25rem;
	}
	.concernees a {
		color: inherit;
		font-weight: 600;
	}
	.concernee-detail {
		font-size: var(--fs-sm);
	}
	/*  Le pli de la synthèse, dans le retrait de l'en-tête de la carte. */
	.pli {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		padding: 0 1.1rem 0.9rem;
	}
	.vers-affaire {
		align-self: flex-end;
		font-size: var(--fs-sm);
		color: var(--color-primary);
	}
	@media (max-width: 480px) {
		.pli {
			padding: 0 0.7rem 0.75rem;
		}
	}
</style>

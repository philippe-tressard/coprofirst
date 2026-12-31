<!--
  **Une liste de membres de l'annuaire de l'espace CS** — conseil syndical ou
  syndic : son chargement, ses fiches, leurs gestes, et « + Nouveau membre ».

  ## 🔴 Pourquoi ce composant (#1539, 02/10/2026)

  `AnnuaireConseil` et `AnnuaireSyndic`, sortis ensemble d'`espace-cs` le
  29/09 (#779), portaient le MÊME squelette : mêmes imports (`listeDepliable`,
  `accordeon`, `CarteMembre`, `EtatListe`), mêmes états (`chargement`,
  `enregistrementIdx`, l'état dépliable), même amorçage `try / catch / finally`,
  mêmes `ajouter` / `retirer` / `delier`, même enregistrement d'une fiche, la
  même boucle câblant sept événements, et le même bouton d'ajout. Soixante
  lignes sur cent quatre-vingt-deux. C'est la duplication que `CarteMembre`
  avait retirée de la FICHE, revenue d'un cran au-dessus — dans son câblage
  (`standards/02` §4 quinquies).

  ## Ce que la liste porte, et ce que chaque côté déclare

  | Porté ici | Déclaré par l'appelant |
  |---|---|
  | le chargement et son échec | ce qu'on charge (`charger`), et l'en-tête qu'il remplit |
  | l'état dépliable, l'accordéon commun aux deux listes | — |
  | ajouter, retirer, délier, enregistrer une fiche | le membre vierge (`nouveau`), l'envoi (`envoyer`) |
  | faire confirmer une fiche liée devenue celle d'un autre (#4386) | — |
  | refuser un enregistrement, avec son motif | le motif (`refus`) — le syndic exige un téléphone |
  | monter / descendre, sauvegardés sans annonce — un échec se dit (#4408) | `ordonnable` — l'ordre du syndic est celui que lit un arrivant |
  | lier et loger la fiche dont on saisit le prénom ou le NOM (`#lib/annuaire-rapprochement`) | si ses membres ont un logement (`localiser`) |
  | — | les gestes en plus (`gestes`), l'accent |
  | — | le contenu des fiches, par les emplacements de `CarteMembre` |

  L'en-tête (AG du conseil, `EnteteSyndic`) reste chez l'appelant : ce sont
  deux objets différents. Il reçoit l'enregistrement commun par l'emplacement
  `entete` (`let:enregistrer`), parce que l'en-tête et chaque fiche envoient la
  même charge utile, entière.
-->
<script lang="ts" generics="T extends MembreBase">
	import { onDestroy, onMount } from 'svelte';
	import { listeMembre } from '#lib/accordeon.ts';
	import {
		SANS_LIEN,
		lienEnregistre,
		rapprochementParNom,
		type ChampDuNom,
		type LienServi,
	} from '#lib/annuaire-rapprochement.ts';
	import { confirmer } from '#lib/confirmation.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { nomSaisiImmediat } from '#lib/apercu-nom.ts';
	import {
		REPLIE,
		ajouter,
		basculer,
		editer,
		retirer,
		type EtatDepliable,
	} from '#lib/listeDepliable.ts';
	import { type Geste } from '#lib/components/ActionsMembre.svelte';
	import CarteMembre, { type MembreBase } from '#lib/components/CarteMembre.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { t } from '#lib/i18n/index.ts';

	/** Les membres — liés (`bind:membres`) : l'appelant les lit pour ses rapprochements. */
	export let membres: T[] = [];
	/** Charge la liste — et, au passage, ce que l'appelant affiche dans son en-tête. */
	export let charger: () => Promise<T[]>;
	/** Un membre vierge, pour « + Nouveau membre ». */
	export let nouveau: () => T;
	/** Envoie la liste ENTIÈRE : l'en-tête et chaque fiche partent ensemble. Rend celle que
	 *  le serveur a enregistrée, dans le même ordre. */
	export let envoyer: (membres: T[]) => Promise<{
		membres: (LienServi & { id: number })[];
	}>;
	/** Ce qui empêche d'enregistrer ce membre, ou `null`. */
	export let refus: (m: T) => string | null = () => null;
	/** Le libellé du bouton d'ajout. */
	export let libelleAjout: string;
	/** La bordure de rôle d'une fiche (`CarteMembre`). */
	export let accent: (m: T) => 'president' | 'principal' | null = () => null;
	/** L'ordre COMPTE : ↑ / ↓ sur chaque fiche, l'ordre sauvegardé sans annonce. */
	export let ordonnable = false;
	/** Les gestes propres à cette liste, rendus après ↑ / ↓. */
	export let gestes: (i: number, m: T) => Geste[] = () => [];
	/** Ces membres habitent la résidence : le NOM saisi les loge aussi. */
	export let localiser = false;

	let chargement = true;
	let enregistrement = false;
	let enregistrementIdx: number | null = null;
	/** Les envois partis et sans réponse : « Délier » attend, il manquerait à ce qui est parti. */
	let envoisEnCours = 0;
	//  La mécanique déplier/éditer/ajouter/retirer : `#lib/listeDepliable` (#640).
	let etat: EtatDepliable = REPLIE;
	//  L'accordéon (30/09/2026) : conseil et syndic n'ont qu'une carte ouverte À
	//  EUX DEUX (`listeMembre`).
	const liste = listeMembre(
		'annuaires',
		() => etat,
		(e) => (etat = e),
	);
	onDestroy(liste.liberer);

	onMount(async () => {
		try {
			membres = await charger();
		} catch {
			toast('error', $t('Erreur chargement annuaire'));
		} finally {
			chargement = false;
		}
	});

	function ajouterMembre() {
		membres = [...membres, nouveau()];
		liste.ouvrir(ajouter(membres.length));
	}
	function retirerMembre(i: number) {
		membres = membres.filter((_, j) => j !== i);
		etat = retirer(etat, i);
	}
	function delier(i: number) {
		membres[i] = { ...membres[i], ...SANS_LIEN, lien_retire: true };
		membres = [...membres];
	}

	const rapprochement = rapprochementParNom(localiser);
	/** Le prénom ou le NOM vient d'être saisi : le SERVEUR dit qui c'est (#2522). */
	async function surNom(i: number, champ: ChampDuNom) {
		const posee = rapprochement.surSaisie(membres[i], champ);
		membres = [...membres]; // le lien d'une frappe précédente vient d'être retiré
		if (await posee) membres = [...membres];
	}
	/**
	 *  Une fiche liée devenue celle d'un autre garde le lien, donc la photo du premier,
	 *  que tous les résidents voient : le conseil le confirme, ou revient à la fiche (#4386).
	 *  Un lien gardé ne se redemande qu'au prochain changement de nom.
	 */
	async function liensConfirmes(): Promise<boolean> {
		await rapprochement.reponses();
		for (const m of membres.filter((m) => m.lien_a_revoir && !m.lien_garde)) {
			const garder = await confirmer({
				titre: $t('Fiche liée à un autre inscrit'),
				message:
					$t(
						'{fiche} : cette fiche reste liée à un autre inscrit, {inscrit}. Les résidents y verront la photo de ce compte.',
						{ fiche: await nomSaisiImmediat(m), inscrit: m.inscrit_nom_affiche ?? '…' },
					) +
					'\n\n' +
					$t('Si ce n’est plus la même personne, revenez à la fiche et cliquez sur « Délier ».'),
				libelleConfirmer: $t('Garder le lien'),
				libelleAnnuler: $t('Revenir à la fiche'),
			});
			if (!garder) {
				liste.ouvrir(editer(membres.indexOf(m)));
				return false;
			}
			m.lien_garde = true;
		}
		return true;
	}
	/**
	 *  Envoie la liste entière ; ce qui est enregistré ne vient plus de la frappe. Chaque
	 *  fiche prend l'identifiant et le lien que le serveur lui donne : sans identifiant, un
	 *  membre ajouté serait recréé — et relié — à l'enregistrement suivant (#4386).
	 */
	async function envoyerTout(): Promise<void> {
		const envoyes = membres;
		envoisEnCours += 1;
		const { membres: enregistres } = await envoyer(envoyes).finally(() => (envoisEnCours -= 1));
		envoyes.forEach((m, i) => {
			const garde = enregistres[i];
			if (garde) Object.assign(m, { id: garde.id, ...lienEnregistre(garde, m) });
		});
		membres = [...membres];
		rapprochement.enregistre();
	}
	/** Confirmer ce que seul l'enregistrement a révélé, la question posée à la frappe étant
	 *  restée sans réponse. Revenir à la fiche ne défait pas ce qui est enregistré : le dire,
	 *  sinon quitter la page vaudrait « Garder le lien » (#4408). */
	async function liensReveles(): Promise<boolean> {
		if (await liensConfirmes()) return true;
		const inscrit = membres[etat.edite ?? -1]?.inscrit_nom_affiche ?? '…';
		toast(
			'warning',
			$t(
				'La fiche est enregistrée, et reste liée à {inscrit}. Pour retirer ce lien, cliquez sur « Délier », puis enregistrez.',
				{ inscrit },
			),
		);
		return false;
	}
	/** Confirmer ce qui doit l'être, envoyer, et le dire. */
	const enregistrer = async (succes: string): Promise<boolean> =>
		(await liensConfirmes()) && (await tenter(envoyerTout, succes)) && (await liensReveles());

	async function deplacer(i: number, sens: -1 | 1) {
		const j = i + sens;
		if (j < 0 || j >= membres.length) return;
		const copie = [...membres];
		[copie[i], copie[j]] = [copie[j], copie[i]];
		membres = copie;
		etat = REPLIE;
		//  Réussi, il ne se dit pas ; sinon, l'ordre affiché n'est pas celui du serveur (#4408).
		if (!(await liensConfirmes())) {
			toast('warning', $t('Le nouvel ordre n’est pas enregistré : il le sera avec la fiche.'));
			return;
		}
		try {
			await envoyerTout();
		} catch (e) {
			const motif = messageErreur(e);
			toast('error', $t('Le nouvel ordre n’est pas enregistré. {motif}', { motif }));
			return;
		}
		await liensReveles();
	}

	/** ↑ (sauf en tête) et ↓ (désactivé en dernier), quand l'ordre compte. */
	function gestesOrdre(i: number): Geste[] {
		if (!ordonnable) return [];
		const ordre: Geste[] = [];
		if (i > 0)
			ordre.push({
				variante: 'deplacer',
				libelle: $t('Monter'),
				icone: 'arrow-up',
				onClic: () => deplacer(i, -1),
			});
		ordre.push({
			variante: 'deplacer',
			libelle: $t('Descendre'),
			icone: 'arrow-down',
			desactive: i === membres.length - 1,
			onClic: () => deplacer(i, 1),
		});
		return ordre;
	}

	/** L'en-tête enregistre la liste entière : chaque membre doit pouvoir l'être. */
	async function enregistrerEnTete(succes: string): Promise<boolean> {
		const fautif = membres.find((m) => refus(m));
		if (fautif) {
			toast(
				'error',
				$t('{motif} pour {nom}', {
					motif: refus(fautif) ?? '',
					nom: (await nomSaisiImmediat(fautif)) || '…',
				}),
			);
			return false;
		}
		enregistrement = true;
		const ok = await enregistrer(succes);
		enregistrement = false;
		return ok;
	}

	async function enregistrerMembre(i: number) {
		const motif = refus(membres[i]);
		if (motif) {
			toast('error', motif);
			return;
		}
		enregistrementIdx = i;
		const nom = await nomSaisiImmediat(membres[i]);
		if (await enregistrer($t('{nom} enregistré', { nom }))) etat = REPLIE;
		enregistrementIdx = null;
	}
</script>

{#if chargement}
	<EtatListe chargement />
{:else}
	<slot name="entete" {enregistrement} enregistrer={enregistrerEnTete} />

	{#each membres as m, i (m)}
		<CarteMembre
			bind:membre={membres[i]}
			ouvert={etat.ouvert === i}
			edite={etat.edite === i}
			enregistrement={enregistrementIdx === i}
			envoiEnCours={envoisEnCours > 0}
			accent={accent(m)}
			gestes={[...gestesOrdre(i), ...gestes(i, m)]}
			detailPropre={$$slots.detail}
			on:basculer={() => liste.ouvrir(basculer(etat, i))}
			on:editer={() => liste.ouvrir(editer(i))}
			on:supprimer={() => retirerMembre(i)}
			on:enregistrer={() => enregistrerMembre(i)}
			on:annuler={() => (etat = REPLIE)}
			on:nom={(e) => surNom(i, e.detail)}
			on:delier={() => delier(i)}
		>
			<svelte:fragment slot="badge"><slot name="badge" membre={m} index={i} /></svelte:fragment>
			<svelte:fragment slot="champs"><slot name="champs" membre={m} index={i} /></svelte:fragment>
			<svelte:fragment slot="edition"><slot name="edition" membre={m} index={i} /></svelte:fragment>
			<svelte:fragment slot="detail"><slot name="detail" membre={m} index={i} /></svelte:fragment>
			<svelte:fragment slot="resume"><slot name="resume" membre={m} index={i} /></svelte:fragment>
		</CarteMembre>
	{/each}

	<button type="button" class="btn btn-sm btn-outline ajout-membre" on:click={ajouterMembre}>
		{libelleAjout}
	</button>
{/if}

<style>
	/*  Le bouton « + Nouveau membre » sous les fiches. Il vivait dans
	    `composants.css` tant que deux composants l'écrivaient (#779) ; il n'en
	    reste qu'un, et le style suit son balisage (#1539). */
	.ajout-membre {
		margin-top: 0.5rem;
	}
</style>

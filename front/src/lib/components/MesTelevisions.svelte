<!--
  Profil › Mes TV (#3182) — appairer sa TV, voir ses TV, les retirer.

  Tout compte, quel que soit son profil, appaire SEUL son Apple TV : elle affiche un
  code court, la personne le saisit ici avec un nom, et la TV reçoit un accès qui ne
  lit que ce que ce compte voit — les alertes, le Fil, la Communauté — sans rien
  écrire (`api/app/auth/jetons_appareil.py`, portée « tv »). Lui seul voit et retire
  ses TV ; le conseil ne les voit pas. Se déconnecter ne les retire pas.

  La forme est celle des cartes du profil (`PersonnesMasquees`) : la liste en lignes
  (`styles/lignes.css`) et ses trois états (`EtatListe`) ; le geste primaire et la
  boîte de création sont ceux de toute liste (`BoutonNouveau`, `FormulaireCreation`,
  `ux-patterns` §14) ; le code se saisit par `ChampCodeAppairage`, le retrait se confirme en rouge.
-->
<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import BoutonNouveau from '#lib/components/BoutonNouveau.svelte';
	import ChampCodeAppairage from '#lib/components/ChampCodeAppairage.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { televisions as televisionsApi, type Television } from '#lib/api/televisions.ts';
	import { LONGUEUR_CODE, RELECTURE_APRES_APPAIRAGE_MS, lettresDuCode } from '#lib/appairage.ts';
	import { essayer } from '#lib/chargement.ts';
	import { confirmer } from '#lib/confirmation.ts';
	import { fmtDateShort, fmtDatetime } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	let liste: Television[] = [];
	let chargement = true;
	let erreur = '';

	let ouvert = false;
	let code = '';
	let nom = '';
	let enCours = false;
	let relecture: ReturnType<typeof setTimeout> | undefined;

	$: complet = lettresDuCode(code).length === LONGUEUR_CODE && nom.trim() !== '';

	async function charger() {
		[liste, erreur] = await essayer(televisionsApi.lister(), []);
		chargement = false;
	}
	onMount(charger);
	onDestroy(() => clearTimeout(relecture));

	function fermer() {
		ouvert = false;
		code = '';
		nom = '';
	}

	async function appairer() {
		if (!complet) return;
		enCours = true;
		try {
			const r = await televisionsApi.appairer({ code_court: lettresDuCode(code), nom: nom.trim() });
			toast(
				'success',
				$t('« {nom} » est appairée : la TV reçoit son accès dans quelques secondes.', {
					nom: r.nom,
				}),
			);
			fermer();
			clearTimeout(relecture);
			relecture = setTimeout(charger, RELECTURE_APRES_APPAIRAGE_MS);
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enCours = false;
		}
	}

	async function retirer(tv: Television) {
		const ok = await confirmer({
			titre: $t('Retirer cette TV'),
			message: $t(
				"« {nom} » cessera aussitôt d'afficher vos alertes, le Fil et la Communauté. Pour la remettre en service, il faudra l'appairer de nouveau.",
				{ nom: tv.nom },
			),
			libelleConfirmer: $t('Retirer'),
			danger: true,
		});
		if (!ok) return;
		try {
			await televisionsApi.retirer(tv.id);
			liste = liste.filter((x) => x.id !== tv.id);
			toast('success', $t('TV retirée'));
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}
</script>

<section class="card carte-televisions">
	<h2 class="section-title">{$t('Mes TV')}</h2>
	<p class="aide">
		{$t(
			"Votre Apple TV affiche vos alertes, le Fil et la Communauté, tels que vous les voyez dans CoproFirst. Elle ne peut rien modifier, et reste en service tant qu'elle s'allume au moins une fois par mois.",
		)}
	</p>
	<div class="actions-onglet">
		<BoutonNouveau {ouvert} libelle={$t('Appairer une TV')} on:basculer={() => (ouvert = true)} />
	</div>

	{#if ouvert}
		<FormulaireCreation titre={$t('Appairer une TV')}>
			<form on:submit|preventDefault={appairer}>
				<p class="aide">
					{$t(
						"Sur votre Apple TV, ouvrez l'application CoproFirst : elle affiche un code de huit lettres, valable dix minutes. Saisissez-le ici.",
					)}
				</p>
				<ChampCodeAppairage id="tv-code" libelle={$t('Code affiché par la TV')} bind:value={code} />
				<div class="field">
					<label for="tv-nom">{$t('Nom de la TV')}<EtoileRequis vide={!nom.trim()} /></label>
					<input
						id="tv-nom"
						type="text"
						bind:value={nom}
						maxlength="80"
						placeholder={$t('Salon')}
					/>
				</div>
				<p class="aide">
					{$t(
						"Toute personne devant l'écran verra ce que vous voyez. N'appairez que la TV que vous avez sous les yeux : un code transmis par quelqu'un d'autre lui ouvrirait votre compte en lecture.",
					)}
				</p>
				<PiedFormulaire {enCours} desactive={!complet} on:annule={fermer} />
			</form>
		</FormulaireCreation>
	{/if}

	<EtatListe
		{chargement}
		{erreur}
		vide={liste.length === 0}
		messageVide={$t('Aucune TV appairée pour le moment.')}
		compact
	>
		<ul class="liste-lignes">
			{#each liste as tv (tv.id)}
				<li>
					<span class="nom">📺 {tv.nom}</span>
					<small class="aide">
						{tv.vu_le
							? $t('Dernière lecture : {date}', { date: fmtDatetime(tv.vu_le) })
							: $t('Aucune lecture pour le moment')}{SEPARATEUR.point}{$t('appairée le {date}', {
							date: fmtDateShort(tv.cree_le),
						})}
					</small>
					<button
						type="button"
						class="btn btn-sm btn-danger"
						aria-label={$t('Retirer la TV {nom}', { nom: tv.nom })}
						on:click={() => retirer(tv)}
					>
						{$t('Retirer')}
					</button>
				</li>
			{/each}
		</ul>
	</EtatListe>
</section>

<style>
	/*  `.section-title`, `.aide`, `.btn`, `.actions-onglet` : la charte (composants.css) ;
	    la liste : `.liste-lignes` (styles/lignes.css). */
	.carte-televisions {
		margin-bottom: 1.5rem;
	}
</style>

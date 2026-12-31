<!--
  « Demandes à traiter » (#4370), au-dessus du registre des badges : les demandes ouvertes, les
  plus anciennes d'abord, et celles qui sont closes, lues quand on les demande.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { demandesAcces, type DemandeDetail, type DemandeLigne } from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { cibleDuHash, revelerCible } from '#lib/deepLink.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { remplacerParId } from '#lib/utils.ts';
	import ListeDemandes from './ListeDemandes.svelte';
	import SaisirDemande from './SaisirDemande.svelte';

	/** Avance à chaque mouvement du stock fait ailleurs. */
	export let revision = 0;
	/** Une demande a bougé : le stock et le registre se relisent. */
	export let onMouvement: () => void;
	export let onAjouterAuStock: (type: string) => void;

	let ouvertes: DemandeLigne[] = [];
	let closes: DemandeLigne[] | null = null;
	let chargement = true;
	let erreur = '';
	let ouverte: number | null = null;
	let closesOuvertes = false;
	let closesEnCours = false;
	let saisie = false;

	onMount(async () => {
		try {
			ouvertes = await demandesAcces.list();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	});

	$: if (!chargement && !erreur && $lieu.url.hash) void viser();

	async function lireCloses() {
		if (closes || closesEnCours) return;
		closesEnCours = true;
		await tenter(async () => (closes = await demandesAcces.list('closes')));
		closesEnCours = false;
	}

	/** Le lien d'une demande déjà close l'ouvre aussi, dans les siennes. */
	async function viser() {
		const id = cibleDuHash('demande-acces');
		if (id === null) return;
		if (!ouvertes.some((d) => d.id === id)) {
			await lireCloses();
			if (!closes?.some((d) => d.id === id)) {
				if (closes) toast('error', $t('Cette demande n’existe plus.'));
				return;
			}
			closesOuvertes = true;
		}
		ouverte = id;
		revelerCible(`demande-acces-${id}`);
	}

	function changer(maj: DemandeDetail) {
		//  Terminée, elle reste sous les yeux : la liste ne se referme pas sur ce qu'on vient
		//  de faire. Elle rejoint les closes à la lecture suivante.
		ouvertes = remplacerParId(ouvertes, maj);
		if (closes) closes = remplacerParId(closes, maj);
		onMouvement();
	}

	/** Supprimée, elle quitte la liste ; le code qu'elle retenait redevient libre. */
	function retirer(id: number) {
		ouvertes = ouvertes.filter((d) => d.id !== id);
		if (closes) closes = closes.filter((d) => d.id !== id);
		ouverte = null;
		onMouvement();
	}

	/** Celle que le conseil vient de saisir s'ouvre : la traiter est ce qui suit. */
	function saisir(demande: DemandeDetail) {
		saisie = false;
		ouvertes = [...ouvertes, demande];
		ouverte = demande.id;
		revelerCible(`demande-acces-${demande.id}`);
		onMouvement();
	}

	async function basculerCloses() {
		closesOuvertes = !closesOuvertes;
		if (closesOuvertes) await lireCloses();
	}
</script>

<section class="bloc">
	<h2 class="section-title">{$t('Demandes à traiter')}</h2>
	{#if saisie}
		<SaisirDemande onSaisie={saisir} onAnnuler={() => (saisie = false)} />
	{:else}
		<div class="actions-onglet">
			<button type="button" class="btn btn-outline btn-sm" on:click={() => (saisie = true)}>
				{$t('+ Saisir une demande')}
			</button>
		</div>
	{/if}
	<EtatListe
		{chargement}
		{erreur}
		vide={ouvertes.length === 0}
		titreErreur={$t('Impossible d’afficher les demandes')}
		titreVide={$t('Aucune demande en attente')}
	>
		<ListeDemandes
			demandes={ouvertes}
			bind:ouverte
			{revision}
			onChange={changer}
			onSupprimee={retirer}
			{onAjouterAuStock}
		/>
	</EtatListe>
	{#if !chargement && !erreur}
		<SectionRepliee
			titre={$t('Demandes closes')}
			compte={closes?.length ?? null}
			ouvert={closesOuvertes}
			surBascule={basculerCloses}
			enSerie
		>
			<EtatListe
				chargement={closesEnCours}
				erreur={closes || closesEnCours ? '' : $t('Chargement impossible')}
				vide={closes?.length === 0}
				titreVide={$t('Aucune demande close')}
			>
				<ListeDemandes
					demandes={closes ?? []}
					bind:ouverte
					{revision}
					onChange={changer}
					onSupprimee={retirer}
					{onAjouterAuStock}
				/>
			</EtatListe>
		</SectionRepliee>
	{/if}
</section>

<style>
	.bloc {
		margin-top: 1rem;
	}
</style>

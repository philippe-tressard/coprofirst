<!--
  **Le conseil syndical dans l'annuaire de l'espace CS** — l'AG qui l'a élu,
  le lien de la communauté WhatsApp, et la fiche de chacun de ses membres.

  Sorti d'`espace-cs/+page.svelte` le 29/09/2026 (#779, modularité) : la page
  faisait 1 356 lignes, et l'onglet Annuaire en portait la moitié. Il s'amorce
  seul, comme `OngletAnnoncesHall`. Un nom saisi se rapproche d'un inscrit et
  d'un logement en le demandant au serveur (`#lib/annuaire-rapprochement`,
  #2522). Son pendant : `AnnuaireSyndic`.

  La LISTE — chargement, fiches, gestes, ajout — vit dans `AnnuaireMembres`
  depuis le 02/10/2026 (#1539) : les deux annuaires la recopiaient. Ne reste
  ici que ce qui est propre au conseil — l'en-tête de l'AG, la localisation et
  le président.
-->
<script lang="ts">
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { confirmer } from '#lib/confirmation.ts';
	import { annuaireAdmin, type MembreConseilAdmin } from '#lib/api/index.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { fmtDateShort } from '#lib/date.ts';
	import { comparerParNom } from '#lib/noms.ts';
	import { nomsConnus, nomSaisiImmediat } from '#lib/apercu-nom.ts';
	import { localisationMembre } from '#lib/utils.ts';
	import { rapprochementParNom, type ChampDuNom } from '#lib/annuaire-rapprochement.ts';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import ActionsMembre from '#lib/components/ActionsMembre.svelte';
	import AnnuaireMembres from '#lib/components/AnnuaireMembres.svelte';
	import { type MembreBase } from '#lib/components/CarteMembre.svelte';
	import { t } from '#lib/i18n/index.ts';

	//  🔴 La forme DÉRIVE de `MembreBase` (civilité, prénom, NOM, inscrit lié),
	//  qui vit dans `CarteMembre` — le composant qui la rend. L'identifiant vient
	//  du type du CLIENT (#1680) : absent pour un membre ajouté à l'écran, que le
	//  serveur créera ; présent, il fait mettre à jour le membre EN PLACE.
	interface MembreCSForm extends MembreBase, Partial<Pick<MembreConseilAdmin, 'id'>> {
		batiment_id: number | null;
		batiment_nom: string | null;
		etage: number | null;
		/** « 2ème étage » — SERVI avec la fiche ou le rapprochement (#2633). */
		etage_libelle: string;
		est_gestionnaire_site: boolean;
		est_president: boolean;
	}

	let agAnnee: number | null = null;
	let agDate = '';
	let whatsappUrl = '';
	let membresCS: MembreCSForm[] = [];
	let enTeteEdite = false;

	async function charger(): Promise<MembreCSForm[]> {
		const donnees = await annuaireAdmin.getCS();
		agAnnee = donnees.ag_annee ?? null;
		agDate = donnees.ag_date ?? '';
		whatsappUrl = donnees.whatsapp_url ?? '';
		//  Les noms servis (`nom_affiche`) : les cartes s'ouvrent nommées, sans attendre (#2633).
		nomsConnus(donnees.membres ?? []);
		//  🔴 L'IDENTIFIANT est rendu tel quel (#1680) : sans lui, `PUT
		//  /admin/annuaire/cs` ne reconnaît personne, supprime et recrée tout le
		//  conseil — `cree_le` remis à l'instant, et autant de « nouveau membre »
		//  au fil. Le serveur réconcilie depuis le 31/08/2026 ; encore faut-il
		//  lui renvoyer ce qu'il a donné.
		const membres = (donnees.membres ?? []).map((m: MembreConseilAdmin): MembreCSForm => ({
			id: m.id,
			genre: m.genre ?? 'Mme',
			prenom: m.prenom ?? '',
			nom: m.nom ?? '',
			batiment_id: m.batiment_id ?? null,
			batiment_nom: m.batiment_nom ?? null,
			etage: m.etage ?? null,
			etage_libelle: m.etage_libelle ?? '',
			user_id: m.user_id ?? null,
			est_gestionnaire_site: m.est_gestionnaire_site ?? false,
			est_president: m.est_president ?? false,
		}));
		return membres.sort((a: MembreCSForm, b: MembreCSForm) => {
			const bat = (a.batiment_nom ?? 'zzz').localeCompare(b.batiment_nom ?? 'zzz', 'fr');
			//  Puis la règle commune — nom, puis prénom (`#lib/noms`).
			return bat !== 0 ? bat : comparerParNom(a, b);
		});
	}

	const nouveau = (): MembreCSForm => ({
		genre: 'Mme',
		prenom: '',
		nom: '',
		batiment_id: null,
		batiment_nom: null,
		etage: null,
		etage_libelle: '',
		user_id: null,
		est_gestionnaire_site: false,
		est_president: false,
	});

	/** Le nom saisi localise le membre (registre importé) et, avec le prénom, le lie à un inscrit —
	 *  le SERVEUR le dit (`GET /admin/annuaire/rapprochement`, #2522). */
	const rapprocher = rapprochementParNom(true);
	async function surNom(i: number, champ: ChampDuNom) {
		const membre = membresCS[i];
		const question = rapprocher(membre, champ);
		membresCS = [...membresCS]; // le lien d'une frappe précédente vient d'être retiré
		const trouve = await question;
		//  La fiche a pu changer pendant la question : on ne touche qu'à la même.
		if (!trouve || membresCS[i] !== membre) return;
		const { batiment_id, batiment_nom, etage, etage_libelle, user_id } = trouve;
		const logement = batiment_id !== null || etage !== null;
		membresCS[i] = {
			...membre,
			...(logement ? { batiment_id, batiment_nom, etage, etage_libelle } : {}),
			user_id: membre.user_id ?? user_id,
		};
		membresCS = [...membresCS];
	}

	/** Un seul président : en désigner un second demande de remplacer le premier. */
	async function surPresident(i: number) {
		if (!membresCS[i].est_president) {
			membresCS[i] = { ...membresCS[i], est_president: false };
			membresCS = [...membresCS];
			return;
		}
		const actuel = membresCS.findIndex((m, j) => m.est_president && j !== i);
		const nouveau = await nomSaisiImmediat(membresCS[i]);
		const remplacer =
			actuel === -1 ||
			(await confirmer({
				titre: $t('Remplacer le président'),
				message:
					$t('Un président existe déjà ({actuel}).', {
						actuel: await nomSaisiImmediat(membresCS[actuel]),
					}) +
					'\n\n' +
					$t('Voulez-vous remplacer par {nouveau} ?', { nouveau }),
				libelleConfirmer: $t('Remplacer'),
			}));
		if (remplacer && actuel !== -1)
			membresCS[actuel] = { ...membresCS[actuel], est_president: false };
		membresCS[i] = { ...membresCS[i], est_president: remplacer };
		membresCS = [...membresCS];
		if (remplacer) toast('info', $t('{nom} est maintenant président du CS', { nom: nouveau }));
	}

	/**
	 *  La charge utile de `putCS`, écrite UNE fois : l'en-tête et chaque fiche
	 *  l'envoient entière. Elle l'a été deux fois, et un champ ajouté à l'une des
	 *  copies serait parti selon le bouton employé.
	 */
	const envoyer = (membres: MembreCSForm[]) =>
		annuaireAdmin.putCS({
			ag_annee: agAnnee,
			ag_date: agDate || null,
			whatsapp_url: whatsappUrl || null,
			membres,
		});
</script>

<AnnuaireMembres
	bind:membres={membresCS}
	{charger}
	{nouveau}
	{envoyer}
	{surNom}
	accent={(m) => (m.est_president ? 'president' : null)}
	libelleAjout={$t('+ Nouveau membre CS')}
>
	<svelte:fragment slot="entete" let:enregistrement let:enregistrer>
		{#if enTeteEdite}
			<div class="form-grid largeur-saisie entete-conseil">
				<label class="field">
					{$t('Voté en AG')}
					<input
						type="number"
						min="2000"
						max="2099"
						placeholder={$t('ex. 2024')}
						bind:value={agAnnee}
					/>
				</label>
				<label class="field">
					{$t("Date de l'AG")}
					<input type="date" bind:value={agDate} />
				</label>
				<label class="field">
					{$t('URL communauté WhatsApp')}
					<input
						type="url"
						placeholder={$t('https://chat.whatsapp.com/...')}
						bind:value={whatsappUrl}
					/>
				</label>
				<!--  🔴 `PiedFormulaire` (12/09/2026) — cf. `EnteteSyndic` : cette rangée
				      était une copie du pied commun sous une autre classe, divergente
				      sur l'ordre des boutons et sur les libellés. -->
				<PiedFormulaire
					enCours={enregistrement}
					soumission={false}
					petit
					on:enregistre={async () =>
						(enTeteEdite = !(await enregistrer($t('Conseil Syndical enregistré'))))}
					on:annule={() => (enTeteEdite = false)}
				/>
			</div>
		{:else}
			<div class="header-summary">
				<span>
					{agAnnee ? $t('AG {annee}', { annee: agAnnee }) : $t('Année AG non renseignée')}{agDate
						? `${SEPARATEUR.point}${fmtDateShort(agDate)}`
						: ''}
				</span>
				{#if whatsappUrl}<span class="lien-whatsapp">
						{SEPARATEUR.point}<a href={whatsappUrl} target="_blank" rel="noopener">
							{$t('WhatsApp')}
						</a>
					</span>{/if}
				<ActionsMembre barre={false} onModifier={() => (enTeteEdite = true)} />
			</div>
		{/if}
	</svelte:fragment>

	<svelte:fragment slot="badge" let:membre={m}>
		<!--  Les rôles se disent par UNE pastille, celle de « Gestionnaire du
		      Site » (23/09/2026, signalé à l'écran) — et une seule fois : le
		      Président paraissait deux fois, ici et dans le résumé. -->
		{#if m.est_gestionnaire_site}
			<span class="summary-role-badge" title={$t('Gestionnaire du Site')}>
				{$t('🏢 Gestionnaire du Site')}
			</span>
		{/if}
		{#if m.est_president}
			<span
				class="summary-role-badge summary-role-badge-president"
				title={$t('Président du Conseil Syndical')}
			>
				{$t('👑 Président')}
			</span>
		{/if}
	</svelte:fragment>

	<svelte:fragment slot="edition" let:membre={m} let:index={i}>
		{#if m.batiment_nom || m.etage != null}
			<div class="localisation-info">&#x1F4CD; {localisationMembre(m, $t)}</div>
		{/if}
		<div class="cs-role-flags">
			<label class="cs-role-flag">
				<input
					type="checkbox"
					checked={membresCS[i].est_president}
					on:change={() => surPresident(i)}
				/>
				<span>{$t('Président du Conseil Syndical')}</span>
			</label>
		</div>
	</svelte:fragment>

	<svelte:fragment slot="detail" let:membre={m}>
		{#if m.batiment_nom || m.etage != null}
			<div class="localisation-info">&#x1F4CD; {localisationMembre(m, $t)}</div>
		{/if}
	</svelte:fragment>

	<svelte:fragment slot="resume" let:membre={m}>
		{#if m.batiment_nom || m.etage != null}
			<span class="summary-loc">&#x1F4CD; {localisationMembre(m, $t)}</span>
		{/if}
		{#if m.user_id}
			<span class="summary-lien">&#x1F517; {$t('Inscrit lié')}</span>
		{/if}
	</svelte:fragment>
</AnnuaireMembres>

<style>
	/*  Seuls la répartition et l'espacement : la peau des contrôles vit dans la
	    charte (`check-styles-nus.mjs`, volet C). */
	.form-grid {
		grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr));
		gap: 0.65rem;
	}
	.entete-conseil {
		margin-bottom: 1rem;
	}
	.lien-whatsapp {
		margin-left: 0.5rem;
	}
	.cs-role-flags {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		margin-top: 0.65rem;
	}
	.cs-role-flag {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		font-size: var(--fs-sm);
		color: var(--color-text);
	}
	.cs-role-flag input {
		accent-color: var(--color-primary);
	}
</style>

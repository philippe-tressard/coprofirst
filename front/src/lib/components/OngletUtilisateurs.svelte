<!--
  **L'onglet « Utilisateurs » de l'administration** — la liste, ses filtres, et
  les gestes sur un compte : rôles, correction, accueil d'un arrivant,
  bannissement de la communauté, suppression.

  ## Pourquoi il vit ici (#779, 30/09/2026)

  `admin/+page.svelte` en portait 284 lignes de balisage et une centaine de
  script, alors que la plupart de ses onglets tiennent en une ligne. C'est un
  découpage (scinder), pas une factorisation : rien n'était écrit deux fois.
  Le bloc a sa responsabilité propre — les comptes —, son état, ses modales et
  ses styles, et ne partage avec la page que la liste, qu'elle charge parce que
  l'onglet Site en lit aussi les gestionnaires possibles.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { admin as adminApi, type UtilisateurAdmin } from '#lib/api/index.ts';
	import {
		adresseChangee,
		annonceLienEnvoye,
		ETIQUETTES_COMPTE,
		formulaireCompte,
	} from '#lib/comptes.ts';
	import { fmtDate } from '#lib/date.ts';
	import { comparerParNom } from '#lib/noms.ts';
	import {
		badgeStatut,
		badgesDeRoles,
		libelleRole,
		libelleStatutAbrege,
		LIBELLES_STATUT_ABREGE,
	} from '#lib/roles.ts';
	import { aRole, currentUser, setUser } from '#lib/stores/auth.ts';
	import GestesRolesCompte from '#lib/components/GestesRolesCompte.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import LegendeRoles from '#lib/components/LegendeRoles.svelte';
	import FiltresUtilisateurs from '#lib/components/FiltresUtilisateurs.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import FormulaireUtilisateur from '#lib/components/FormulaireUtilisateur.svelte';
	import Modale from '#lib/components/Modale.svelte';
	import ModaleAccueilArrivant from '#lib/components/ModaleAccueilArrivant.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { confirmerPuis, SUPPRESSION } from '#lib/confirmation.ts';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { t } from '#lib/i18n/index.ts';

	/** La liste des comptes — chargée par la page (l'onglet Site la lit aussi). */
	export let utilisateurs: UtilisateurAdmin[] = [];
	export let chargement = false;
	/** Non vide = la liste n'a pas pu être lue : elle ne se dit pas vide (#1459). */
	export let erreur = '';
	export let batimentsList: { id: number; numero: string }[] = [];
	export let batimentsMap: Record<number, string> = {};
	/** Relit la liste (la page la charge : l'onglet Site en lit aussi les comptes). */
	export let recharger: () => unknown = () => {};

	$: pourSoi = roleEnCours?.user.id === $currentUser?.id;

	let userSearch = '';
	let userStatutFilter = '';
	let userCompteFilter = '';
	let roleEnCours: { user: UtilisateurAdmin; role: string; action: 'ajouter' | 'retirer' } | null =
		null;
	let editUser: UtilisateurAdmin | null = null;
	let editForm = formulaireCompte();
	/** Le mot de passe de l'administrateur, si l'adresse change (#1549) — jamais gardé. */
	let motDePasseAdmin = '';

	//  La phrase vient du serveur (`annonce`, #2522) : l'app iOS dit la même.
	async function relancerAutoMatch(userId: number) {
		try {
			const { annonce } = await adminApi.autoMatchUtilisateur(userId);
			toast(annonce.ton, annonce.texte);
			await recharger();
		} catch (e) {
			toast('error', messageErreur(e, $t('Erreur auto-match')));
		}
	}

	//  L'accueil d'un arrivant : sa modale porte son état et son envoi.
	let accueilPour: UtilisateurAdmin | null = null;

	function demanderRole(u: UtilisateurAdmin, role: string, action: 'ajouter' | 'retirer') {
		roleEnCours = { user: u, role, action };
	}

	async function confirmerRole() {
		if (!roleEnCours) return;
		const { user, role, action } = roleEnCours;
		try {
			//  🔴 Les deux méthodes EXISTAIENT dans le client et n'étaient appelées
			//  nulle part (#801) : l'écran construisait l'URL dans un ternaire, ce
			//  qui la rendait invisible à toute recherche par route. C'est la forme
			//  la plus tenace du contournement — la chaîne recopiée ne ressemble
			//  même plus à une route.
			const updated = await (action === 'ajouter'
				? adminApi.ajouterRole(user.id, role)
				: adminApi.retirerRole(user.id, role));
			const valeurs = { role: libelleRole(role, $t), nom: user.nom_affiche };
			toast(
				'success',
				action === 'ajouter'
					? $t('Rôle {role} ajouté à {nom}.', valeurs)
					: $t('Rôle {role} retiré de {nom}.', valeurs),
			);
			//  Relire la LISTE, pas la seule ligne : les gestes servis d'un compte
			//  dépendent des autres (« jamais retiré à son dernier titulaire »,
			//  `gestes_roles`, #2618) — retirer Admin à l'un change ce qu'on offre à l'autre.
			await recharger();
			//  Un rôle qu'on se retire à soi-même vaut aussitôt : sans Admin, la garde
			//  d'`admin/+layout.svelte` ramène au tableau de bord — ou, à l'opérateur,
			//  `BarreOnglets` ramène sur sa supervision (#2029).
			if ($currentUser && user.id === $currentUser.id) {
				setUser({ ...$currentUser, role: updated.role, roles: updated.roles });
			}
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			roleEnCours = null;
		}
	}

	function openEdit(u: UtilisateurAdmin) {
		editForm = formulaireCompte(u);
		editUser = u;
		motDePasseAdmin = '';
	}

	async function saveEdit() {
		if (!editUser) return;
		//  Une autre adresse n'est qu'une DEMANDE (#1549) : le mot de passe de
		//  l'administrateur, un lien à la nouvelle adresse, un avis à l'actuelle —
		//  qui reste celle du compte jusqu'à ce que le titulaire clique.
		const changee = adresseChangee(editForm.email, editUser.email);
		try {
			const updated = await adminApi.modifierUtilisateur(editUser.id, {
				...editForm,
				...(changee ? { mot_de_passe_actuel: motDePasseAdmin } : {}),
			});
			utilisateurs = utilisateurs.map((u) => (u.id === editUser!.id ? { ...u, ...updated } : u));
			toast(
				'success',
				changee
					? `${$t('Utilisateur mis à jour.')} ${annonceLienEnvoye(editForm.email, true)}`
					: $t('Utilisateur mis à jour.'),
			);
			editUser = null;
			motDePasseAdmin = '';
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}

	/**  Supprimer un compte — confirmé par `SUPPRESSION`, comme toute suppression
	 *   définitive (`lint:suppression-confirmee`, #779). La modale écrite ici à la
	 *   main disait la même chose autrement, et rendait « Erreur » là où l'API
	 *   expliquait pourquoi : `confirmerPuis` passe par `messageErreur`. */
	function supprimerUtilisateur(u: UtilisateurAdmin) {
		return confirmerPuis(
			SUPPRESSION($t('Le compte de {nom} ({email}).', { nom: u.nom_affiche, email: u.email })),
			$t('{nom} supprimé.', { nom: u.nom_affiche }),
			async () => {
				await adminApi.supprimerUtilisateur(u.id);
				utilisateurs = utilisateurs.filter((x) => x.id !== u.id);
			},
		);
	}

	async function toggleBanCommunaute(u: UtilisateurAdmin) {
		//  Jugé à l'heure du SERVEUR (`communaute_banni`, #2618), plus à celle du navigateur.
		const interdit = !u.communaute_banni;
		try {
			const updated = await adminApi.banCommunaute(u.id, { interdit });
			await recharger();
			if (interdit) {
				const msg = updated.communaute_interdit
					? $t('{nom} banni définitivement de la communauté.', { nom: u.nom_affiche })
					: $t('{nom} banni de la communauté pour 1 mois (probatoire).', { nom: u.nom_affiche });
				toast('success', msg);
			} else {
				toast('success', $t('{nom} réautorisé à la communauté.', { nom: u.nom_affiche }));
			}
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}

	$: nbCS = utilisateurs.filter((u) => (u.roles ?? [u.role]).includes('conseil_syndical')).length;

	$: filteredUsers = utilisateurs
		.filter((u) => {
			if (userStatutFilter && u.statut !== userStatutFilter) return false;
			if (userCompteFilter === 'actif' && !u.actif) return false;
			if (userCompteFilter === 'inactif' && u.actif) return false;
			return contientTousLesMots([u.prenom, u.nom, u.email], userSearch);
		})
		.sort(comparerParNom);

	// Rôles actifs : affiche les rôles réels (P·R·E·CS·A) depuis u.roles
	function userBatimentLabel(u: UtilisateurAdmin): string {
		if (u.batiment_id && batimentsMap[u.batiment_id]) return batimentsMap[u.batiment_id];
		if (u.batiment_nom) return u.batiment_nom;
		if (u.batiment_id) return $t('Bât. {numero}', { numero: u.batiment_id });
		return '—';
	}
</script>

{#if chargement || erreur}
	<EtatListe {chargement} {erreur} titreErreur={$t('Impossible d’afficher les utilisateurs')} />
{:else}
	<LegendeRoles />
	<!--  Recherche, filtres en pastilles, compteurs (#1329). -->
	<FiltresUtilisateurs
		bind:recherche={userSearch}
		bind:statut={userStatutFilter}
		bind:compte={userCompteFilter}
		affiches={filteredUsers.length}
		total={utilisateurs.length}
		{nbCS}
	/>

	{#if filteredUsers.length === 0}
		<div class="empty-state"><h3>{$t('Aucun résultat')}</h3></div>
	{:else}
		<div class="card">
			<table class="table">
				<thead>
					<tr>
						<th>{$t('Nom')}</th><th>{$t('E-mail')}</th><th>{$t('Type')}</th><th>
							{$t('Bâtiment')}
						</th>
						<th>{$t('Compte')}</th><th>{$t('Rôles actifs')}</th>
						<th>{$t('Ajouter / Retirer un rôle')}</th><th>{$t('Actions')}</th>
					</tr>
				</thead>
				<tbody>
					{#each filteredUsers as u (u.id)}
						<tr class:row-cs={aRole(u, 'conseil_syndical')} class:row-inactive={!u.actif}>
							<td class="nom-compte">
								{u.nom_affiche}
								{#if u.statut === 'locataire' && u.nom_proprietaire}
									<div class="precision-compte">
										{$t('🏠 Bailleur : {nom}', { nom: u.nom_proprietaire })}
									</div>
								{/if}
								<!--  Trois états, dont « sans objet » en gris (26/09/2026) : l'état
								      vient du serveur, les mots de `#lib/comptes`. -->
								<div class="user-tags">
									<!--  La table de `#lib/comptes` garde son français : traduite ici. -->
									{#each ETIQUETTES_COMPTE as etq (etq.cle)}
										{@const e = u.etiquettes?.[etq.cle] ?? 'manque'}
										{@const aide =
											e === 'ok' ? etq.ok : e === 'manque' ? etq.manque : etq.sansObjet}
										<span
											class="utag"
											class:utag-ok={e === 'ok'}
											class:utag-manque={e === 'manque'}
											class:utag-sans_objet={e === 'sans_objet'}
											title={aide && $t(aide)}
										>
											{$t(etq.libelle)}
										</span>
									{/each}
								</div>
							</td>
							<td class="text-muted-md">{u.email}</td>
							<td>
								<Badge teinte={badgeStatut(u.statut)}>
									{u.statut ? libelleStatutAbrege(u.statut, $t) : '—'}
								</Badge>
							</td>
							<td>
								<span class="badge badge-gray">{userBatimentLabel(u)}</span>
							</td>
							<td>
								{#if u.actif}
									<span class="badge badge-green">{$t('Actif')}</span>
								{:else if u.email_verifie === false}
									<span class="badge badge-orange" title={$t('Email non vérifié')}>
										{$t('Email non vérifié')}
									</span>
								{:else}
									<span class="badge badge-gray">{$t('En attente')}</span>
								{/if}
								<!--  #1580 : averti de sa suppression pour inactivité ; s'efface à la reconnexion. -->
								{#if u.purge_avertie_le}
									<div
										class="purge-avertie"
										title={$t(
											"Supprimé trente jours après cet avertissement s'il ne se reconnecte pas",
										)}
									>
										{$t('⏳ Inactif, averti le {date}', { date: fmtDate(u.purge_avertie_le) })}
									</div>
								{/if}
							</td>
							<td>
								<div class="liste-badges">
									{#each badgesDeRoles(u.roles?.length ? u.roles : [u.role], $t) as d (d.label)}
										<Badge teinte={d.cls}>{d.label}</Badge>
									{/each}
								</div>
							</td>
							<td>
								<GestesRolesCompte {u} demander={demanderRole} />
							</td>
							<td>
								<div class="action-row">
									<button
										class="btn-icon-edit"
										aria-label={$t('Modifier')}
										title={$t('Modifier')}
										on:click={() => openEdit(u)}
									>
										<IconeAction icone="pencil" />
									</button>
									<button
										class="btn-icon"
										aria-label={$t('Accueil nouvel arrivant')}
										title={$t('Accueil nouvel arrivant')}
										on:click={() => (accueilPour = u)}
									>
										<IconeAction icone="home" />
									</button>
									{#if u.actif && !u.has_lots}
										<button
											class="btn-icon"
											aria-label={$t('Rejouer auto-match lots')}
											title={$t('Rejouer auto-match lots')}
											on:click={() => relancerAutoMatch(u.id)}
										>
											<IconeAction icone="refresh-cw" />
										</button>
									{/if}
									<button
										class={u.communaute_banni ? 'btn-icon-success' : 'btn-icon-warn'}
										aria-label={u.communaute_banni
											? $t('Autoriser la communauté')
											: $t('Interdire la communauté')}
										title={u.communaute_interdit
											? $t('Banni définitivement — cliquer pour débannir')
											: u.communaute_banni
												? $t('Banni 1 mois (probatoire) — cliquer pour débannir')
												: $t('Interdire la communauté')}
										on:click={() => toggleBanCommunaute(u)}
									>
										<!--  Au trait (10/10/2026) : banni pour de bon, banni pour un
										      mois — le sablier dit le temps qui reste —, ou autorisé et
										      le cadenas pose l'interdiction. Il n'y a pas de cadenas
										      OUVERT au catalogue : le sablier dit mieux l'état probatoire. -->
										<IconeAction
											icone={u.communaute_interdit
												? 'ban'
												: u.communaute_banni
													? 'hourglass'
													: 'lock'}
										/>
									</button>
									<button
										class="btn-icon-danger"
										aria-label={$t('Supprimer')}
										title={$t('Supprimer')}
										on:click={() => void supprimerUtilisateur(u)}
									>
										<IconeAction icone="trash-2" />
									</button>
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
{/if}

<!-- Modal de confirmation rôle -->
{#if roleEnCours}
	<Modale
		titre={$t('Confirmer')}
		classeBoite="modal-box card modal-sm"
		on:fermer={() => (roleEnCours = null)}
	>
		<p class="question-role">
			{roleEnCours.action === 'ajouter' ? $t('Ajouter le rôle') : $t('Retirer le rôle')}
			<strong>{libelleRole(roleEnCours.role, $t)}</strong>
			{roleEnCours.action === 'ajouter' ? $t('à') : $t('de')}
			<strong>{pourSoi ? $t('votre compte') : roleEnCours.user.nom_affiche}</strong> ?
			<br />
			{#if pourSoi && roleEnCours.action === 'retirer' && roleEnCours.role === 'admin'}
				<span class="text-muted-sm">
					{aRole(roleEnCours.user, 'operateur')
						? $t("Vous n'y garderez que la supervision de la plateforme.")
						: $t("Vous perdrez aussitôt l'accès à l'administration.")}
				</span>
			{:else if !pourSoi}
				<span class="text-muted-sm">{$t('Cette personne recevra une notification.')}</span>
			{/if}
		</p>
		<div class="modal-footer">
			<button class="btn btn-outline" on:click={() => (roleEnCours = null)}>{$t('Annuler')}</button>
			<button class="btn btn-primary" on:click={confirmerRole}>{$t('Confirmer')}</button>
		</div>
	</Modale>
{/if}

<!-- Modal édition utilisateur -->
<!-- Éditer un objet existant → la modale, qui déclare son geste (§14 bis, #640). -->
{#if editUser}
	<!--  La CORRECTION d'un utilisateur — la même boîte que partout depuis le
	      06/09/2026 (`ux-patterns` §14 bis). `cle` fait remonter le formulaire
	      quand on passe d'un utilisateur à un autre : la liste est longue, et
	      sans elle le second clic serait muet. -->
	<FormulaireCreation titre={$t("Modifier l'utilisateur")} cle={editUser}>
		<FormulaireUtilisateur
			bind:editForm
			adresseActuelle={editUser.email}
			bind:motDePasse={motDePasseAdmin}
			statutLabels={LIBELLES_STATUT_ABREGE}
			{batimentsList}
			onAnnuler={() => (editUser = null)}
			onEnregistrer={saveEdit}
		/>
	</FormulaireCreation>
{/if}

{#if accueilPour}
	<ModaleAccueilArrivant
		utilisateur={accueilPour}
		{batimentsMap}
		on:fermer={() => (accueilPour = null)}
	/>
{/if}

<style>
	.row-cs td {
		background: var(--color-info-fond);
	}
	.row-inactive td {
		opacity: 0.6;
	}
	/*  La charte porte fond, bordure, rayon, curseur et couleur ;
    seuls la taille et le remplissage sont propres a cet ecran (#607, 28/08/2026). */
	.btn-outline {
		font-size: var(--fs-sm);
		padding: 0.3rem 0.7rem;
	}
	@media (hover: hover) and (pointer: fine) {
		.btn-outline:hover {
			border-color: var(--color-primary);
			color: var(--color-primary);
		}
	}
	.user-tags {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem;
		margin-top: 0.15rem;
	}
	.purge-avertie {
		margin-top: 0.15rem;
		font-size: var(--fs-xs);
		color: var(--color-warning-texte);
	}
	.utag {
		font-size: var(--fs-3xs);
		font-weight: 600;
		padding: 0.05rem 0.35rem;
		border-radius: 4px;
		line-height: 1.3;
	}
	.utag-ok {
		background: var(--color-success-fond);
		color: var(--color-success-texte);
	}
	.utag-manque {
		background: var(--color-danger-fond);
		color: var(--color-danger);
	}
	.utag-sans_objet {
		background: var(--color-neutre-fond);
		color: var(--color-text-muted);
	}
	.nom-compte {
		font-weight: 500;
	}
	.precision-compte {
		font-size: var(--fs-xs);
		color: var(--color-text-muted);
		margin-top: 0.15rem;
	}
	.liste-badges {
		display: flex;
		gap: 0.3rem;
		flex-wrap: wrap;
	}
	.question-role {
		font-size: var(--fs-base);
		margin-bottom: 1rem;
	}
</style>

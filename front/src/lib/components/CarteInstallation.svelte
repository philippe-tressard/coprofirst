<!--
  Le bloc **Installation** d'Administration › Exploitation › Installation (#1761, onglet propre depuis #2062) : le rôle de cette
  installation dans la distribution CoproFirst, et l'écart de sa version.

  Exigence de l'auteur, 08/10/2026 : « savoir si l'instance est le master
  (git => main) ou une réplique ». Une réplique suit la version que son bail lui
  fait installer (le tag `vX.Y.Z`, #3009) — la branche `replica` est retirée.

  - Le rôle vient du SERVEUR (`ROLE_INSTALLATION`), jamais d'une déduction de
    l'écran : un rôle absent s'affiche « Inconnu », jamais « Référence ».
  - L'écart se MESURE contre le dépôt, par le service « Vérification de la
    version », coupé par défaut (rien ne sort sans accord, §4.10 règle 9) ; coupé
    ou injoignable, il dit « non vérifié », jamais « à jour ».
  - Ce rôle n'est pas celui d'un nœud dans la haute disponibilité : les deux
    Raspberry Pi sont ENSEMBLE la référence ; le nœud qui sert se lit au pied de page.

  **Inscription au registre** (R2 #1878, arbitrage du 13/10/2026 : ici, à l'opérateur) :
  l'état de l'installation auprès de la référence — limitée, active, suspendue — et
  sa raison, APPLIQUÉS à une réplique depuis R6 (#1882) : limitée, elle n'ouvre pas
  plus de comptes actifs que le plafond ; suspendue, elle est en lecture seule. Au
  retour au constat (`REGISTRE_CONSTAT`), la carte le dit. L'opérateur y saisit
  le contact de l'administrateur d'installation et accepte les conditions EN VIGUEUR,
  dont le texte se lit ici même : on ne s'engage pas sur un texte qu'on n'a pas vu.
-->
<script lang="ts">
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { onMount } from 'svelte';
	import pkg from '../../../package.json';
	import SectionFormulaire from './SectionFormulaire.svelte';
	import EtatListe from './EtatListe.svelte';
	import EtoileRequis from './EtoileRequis.svelte';
	import {
		instance,
		type ConditionsInscription,
		type EtatInstallation,
		type InscriptionInstallation,
	} from '#lib/api/index.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtDatetime } from '#lib/date.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { lienSource } from '#lib/plateforme.ts';
	import TexteMarkdown from '#lib/components/TexteMarkdown.svelte';
	import { t } from '#lib/i18n/index.ts';

	let etat: EtatInstallation | null = null;
	let chargement = true;
	let erreur = '';

	let inscription: InscriptionInstallation | null = null;
	let chargementInscription = true;
	let erreurInscription = '';
	let conditions: ConditionsInscription | null = null;
	let formulaireOuvert = false;
	let envoi = false;
	let renouvellement = false;
	let prenom = '';
	let nom = '';
	let courriel = '';
	let telephone = '';
	let accepte = false;

	onMount(async () => {
		try {
			etat = await instance.installation();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
		try {
			inscription = await instance.inscription();
		} catch (e) {
			erreurInscription = messageErreur(e);
		} finally {
			chargementInscription = false;
		}
	});

	/** Les noms techniques que l'aide cite : les mêmes dans toutes les langues (#3301). */
	const CODE = {
		variableRole: 'ROLE_INSTALLATION',
		env: '.env',
		reference: 'reference',
		replique: 'replique',
		fichier: 'COPROPRIETES_FICHIER',
		essai: 'INSTALLATION_ESSAI',
	};

	/** L'état, dit en clair — `reference` et `essai` ne sont jamais limités. */
	$: LIBELLES_INSCRIPTION = {
		reference: $t('Référence'),
		essai: $t('Essai'),
		limitee: $t('Limitée'),
		active: $t('Active'),
		suspendue: $t('Suspendue'),
	} satisfies Record<InscriptionInstallation['etat'], string>;

	async function ouvrirFormulaire() {
		formulaireOuvert = !formulaireOuvert;
		if (!formulaireOuvert) return;
		const c = inscription?.contact;
		prenom = c?.prenom ?? '';
		nom = c?.nom ?? '';
		courriel = c?.courriel ?? '';
		telephone = c?.telephone ?? '';
		accepte = false;
		try {
			conditions = await instance.conditionsInscription();
		} catch (e) {
			toast('error', messageErreur(e));
		}
	}

	async function inscrire() {
		if (!conditions) return;
		envoi = true;
		try {
			inscription = await instance.inscrire({
				prenom,
				nom,
				courriel,
				telephone: telephone.trim() || null,
				conditions_acceptees: conditions.version,
				accepte,
			});
			formulaireOuvert = false;
			toast(
				'success',
				$t('Installation inscrite : {identifiant}', {
					identifiant: inscription.identifiant ?? '',
				}).trim(),
			);
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			envoi = false;
		}
	}

	async function renouveler() {
		renouvellement = true;
		try {
			inscription = await instance.renouvelerBail();
			toast('success', $t('Bail demandé à la référence.'));
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			renouvellement = false;
		}
	}

	/** La ligne « À jour ? », dite en clair — la mesure, ou pourquoi il n'y en a pas. */
	function ecart(e: EtatInstallation): { texte: string; ton: 'ok' | 'alerte' | 'neutre' } {
		if (e.etat === 'a_jour')
			return { texte: $t('À jour sur {branche}', { branche: `${e.branche}` }), ton: 'ok' };
		if (e.etat === 'en_retard')
			return {
				texte: $t('{n} commit(s) de retard sur {branche}', {
					n: `${e.retard}`,
					branche: `${e.branche}`,
				}),
				ton: 'alerte',
			};
		if (e.etat === 'ecart')
			return { texte: $t('Écart : {detail}', { detail: `${e.detail}` }), ton: 'alerte' };
		return { texte: $t('Non vérifié — {detail}', { detail: `${e.detail}` }), ton: 'neutre' };
	}
</script>

<section class="card config-section">
	<SectionFormulaire titre={$t('Installation')} icone="layers" />
	<EtatListe {chargement} {erreur} vide={!etat}>
		{#if etat}
			{@const e = ecart(etat)}
			<dl class="installation">
				<dt>{$t('Rôle')}</dt>
				<dd>
					<strong>{etat.libelle}</strong>
					{#if etat.branche}{SEPARATEUR.tiret}<PhraseBalisee
							phrase={$t('suit {branche}')}
							code={{ branche: etat.branche }}
						/>{/if}
					{#if etat.role === 'inconnu'}
						<p class="aide">
							<PhraseBalisee
								phrase={$t(
									'{variable} n’est pas déclaré dans le {env} de l’installation : {reference} ou {replique}.',
								)}
								code={{
									variable: CODE.variableRole,
									env: CODE.env,
									reference: CODE.reference,
									replique: CODE.replique,
								}}
							/>
						</p>
					{/if}
				</dd>
				<dt>{$t('Copropriétés servies')}</dt>
				<dd class:ton-alerte={etat.commune && etat.nombre_coproprietes === null}>
					{#if !etat.commune}
						{$t('Une seule')}
					{:else if etat.nombre_coproprietes === null}
						{$t('Installation commune')}{SEPARATEUR.tiret}{etat.detail_coproprietes}
					{:else}
						{$t('Installation commune ({n})', { n: fmtNombre(etat.nombre_coproprietes) })}
					{/if}
					<p class="aide">
						<PhraseBalisee
							phrase={$t(
								'Décidé par l’exploitant du serveur ({fichier} dans le {env}), pas un réglage de l’administration.',
							)}
							code={{ fichier: CODE.fichier, env: CODE.env }}
						/>
					</p>
				</dd>
				<dt>{$t('Version')}</dt>
				<dd>
					{`v${pkg.version}`}{#if etat.empreinte}&nbsp;·&nbsp;<a
							href={lienSource(etat.empreinte)}
							target="_blank"
							rel="noopener noreferrer"
						>
							<code>{etat.empreinte}</code>
						</a>{/if}
				</dd>
				<dt>{$t('En service depuis')}</dt>
				<dd>{fmtDatetime(etat.demarree_le)}</dd>
				<dt>{$t('À jour ?')}</dt>
				<dd class:ton-ok={e.ton === 'ok'} class:ton-alerte={e.ton === 'alerte'}>
					{e.texte}
					{#if !etat.verification_active && etat.branche}
						<p class="aide">
							{$t(
								'Le service « Vérification de la version » s’active dans Administration › Services : seul le commit de l’image part vers le dépôt public.',
							)}
						</p>
					{/if}
				</dd>
			</dl>
		{/if}
	</EtatListe>

	<SectionFormulaire titre={$t('Inscription au registre')} icone="shield-check" />
	<EtatListe chargement={chargementInscription} erreur={erreurInscription} vide={!inscription}>
		{#if inscription}
			{@const i = inscription}
			<dl class="installation">
				<dt>{$t('État')}</dt>
				<dd
					class:ton-ok={i.etat === 'active' || i.etat === 'reference'}
					class:ton-alerte={i.etat === 'limitee' || i.etat === 'suspendue'}
				>
					<strong>{LIBELLES_INSCRIPTION[i.etat]}</strong>{SEPARATEUR.tiret}{i.raison}
					<p class="aide">
						{#if !i.applique}
							{$t('Constaté seulement')}{SEPARATEUR.tiret}{$t(
								'sauf les services : une réplique n’allume que ceux que la référence autorise.',
							)}
						{:else if i.etat === 'limitee'}
							{$t('Appliqué : au plus {n} comptes actifs', {
								n: fmtNombre(i.plafond_comptes_actifs),
							})}{SEPARATEUR.tiret}{$t(
								'le suivant est refusé, aucun compte existant n’est touché. Aucun service ni mise à jour automatique.',
							)}
						{:else if i.etat === 'suspendue'}
							{$t('Appliqué : lecture seule')}{SEPARATEUR.tiret}{$t(
								'l’export reste ouvert à l’administrateur de la copropriété. Seule la référence la rétablit :',
							)}
							<PhraseBalisee
								phrase={$t('{bouton} le lui redemande.')}
								italique={{ bouton: $t('Renouveler le bail') }}
							/>
						{:else}
							{$t('Appliqué : une réplique n’allume que les services que la référence autorise.')}
						{/if}
					</p>
				</dd>
				{#if i.identifiant}
					<dt>{$t('Identifiant')}</dt>
					<dd>
						<code>{i.identifiant}</code>{#if i.canal}{SEPARATEUR.point}<PhraseBalisee
								phrase={$t('canal {canal}')}
								code={{ canal: i.canal }}
							/>{/if}
					</dd>
				{/if}
				{#if i.services}
					<dt>{$t('Services autorisés')}</dt>
					<dd>{i.services.length ? i.services.join(', ') : $t('aucun')}</dd>
				{/if}
				{#if i.echeance}
					<dt>{$t('Bail jusqu’au')}</dt>
					<dd>{fmtDatetime(i.echeance)}</dd>
				{/if}
				{#if i.dernier_renouvellement_le}
					<dt>{$t('Renouvelé le')}</dt>
					<dd class:ton-alerte={i.renouvellement_en_retard}>
						{fmtDatetime(i.dernier_renouvellement_le)}
					</dd>
				{/if}
				{#if i.dernier_rapport_le}
					<dt>{$t('Dernier rapport')}</dt>
					<dd>{fmtDatetime(i.dernier_rapport_le)}</dd>
				{/if}
				{#if i.derniere_erreur}
					<dt>{$t('Dernière erreur')}</dt>
					<dd class="ton-alerte">{i.derniere_erreur}</dd>
				{/if}
				{#if i.contact}
					<dt>{$t('Administrateur')}</dt>
					<dd>{i.contact.nom_affiche}{SEPARATEUR.tiret}{i.contact.courriel}</dd>
				{/if}
			</dl>
			{#if i.essai_refuse}
				<p class="aide">
					<PhraseBalisee
						phrase={$t(
							'{code} est posé mais refusé : il n’est admis que pour un hôte local ou une base en mémoire.',
						)}
						code={{ code: CODE.essai }}
					/>
				</p>
			{/if}

			{#if i.peut_s_inscrire}
				<div class="gestes-inscription">
					<button
						class="btn"
						type="button"
						aria-expanded={formulaireOuvert}
						on:click={ouvrirFormulaire}
					>
						{i.identifiant ? $t('Mettre à jour le contact') : $t('Inscrire l’installation')}
					</button>
					{#if i.identifiant}
						<button class="btn" type="button" on:click={renouveler} disabled={renouvellement}>
							{renouvellement ? $t('Demande…') : $t('Renouveler le bail')}
						</button>
					{/if}
				</div>

				{#if formulaireOuvert}
					<form class="inscription" on:submit|preventDefault={inscrire}>
						<p class="aide">
							{$t(
								'Le contact de l’administrateur de l’installation part à la référence ({url}), qui l’archive avec les conditions acceptées. Aucune donnée de résident n’en fait partie.',
								{ url: i.registre_url },
							)}
						</p>
						<div class="field">
							<label for="ins-prenom">{$t('Prénom')}<EtoileRequis vide={!prenom.trim()} /></label>
							<input id="ins-prenom" type="text" maxlength="80" bind:value={prenom} required />
						</div>
						<div class="field">
							<label for="ins-nom">{$t('Nom')}<EtoileRequis vide={!nom.trim()} /></label>
							<input id="ins-nom" type="text" maxlength="80" bind:value={nom} required />
						</div>
						<div class="field">
							<label for="ins-courriel">
								{$t('Courriel')}<EtoileRequis vide={!courriel.trim()} />
							</label>
							<input id="ins-courriel" type="email" bind:value={courriel} required />
						</div>
						<div class="field">
							<label for="ins-telephone">{$t('Téléphone')}</label>
							<input id="ins-telephone" type="tel" maxlength="30" bind:value={telephone} />
						</div>
						{#if conditions}
							<!--  Le texte des conditions est juridique : il reste en français (#3303) ;
						      son nom accessible et la case suivent la langue. -->
							<div lang="fr">
								<TexteMarkdown
									texte={conditions.texte}
									libelle={$t('Conditions d’inscription, version {version}', {
										version: conditions.version,
									})}
								/>
							</div>
							<label class="case">
								<input type="checkbox" bind:checked={accepte} />
								<span>
									{$t('J’accepte les conditions d’inscription (version {version})', {
										version: conditions.version,
									})}
								</span>
							</label>
						{/if}
						<div class="form-actions">
							<button
								class="btn btn-primary"
								type="submit"
								disabled={envoi ||
									!accepte ||
									!conditions ||
									!prenom.trim() ||
									!nom.trim() ||
									!courriel.trim()}
							>
								{envoi ? $t('Enregistrement…') : $t('Enregistrer')}
							</button>
						</div>
					</form>
				{/if}
			{/if}
		{/if}
	</EtatListe>
</section>

<style>
	.installation {
		display: grid;
		grid-template-columns: max-content 1fr;
		gap: 0.4rem 1rem;
		margin: 0;
	}
	.installation dt {
		color: var(--color-text-muted);
	}
	.installation dd {
		margin: 0;
	}
	.ton-ok {
		color: var(--color-success-texte);
	}
	.ton-alerte {
		color: var(--color-warning-texte);
	}
	.gestes-inscription {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 0.75rem;
	}
	.inscription {
		margin-top: 0.75rem;
	}
	@media (max-width: 480px) {
		.installation {
			grid-template-columns: 1fr;
		}
		.installation dd {
			margin-bottom: 0.4rem;
		}
	}
</style>

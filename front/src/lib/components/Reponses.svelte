<!--
  Composant partagé « Réponses » — utilisé par la boîte à idées, les petites
  annonces et les sondages pour une UX cohérente.

  Chaque réponse affiche nom + bâtiment + rôle de l'auteur. Les réponses du
  conseil syndical (est_cs) sont mises en avant (bord + fond bleu, ⭐) et
  remontées en tête (tri fait côté serveur). Le parent gère l'appel API via
  les callbacks onSubmit / onDelete (puis rafraîchit la liste).
-->
<script lang="ts">
	import type { ReponseCommunaute } from '#lib/api/index.ts';
	import { fmtDateShort } from '#lib/date.ts';

	import { confirmer, SUPPRESSION } from '#lib/confirmation.ts';
	import { onDestroy } from 'svelte';
	import { membre } from '#lib/accordeon.ts';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { masquer } from '#lib/masquages.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	export let reponses: ReponseCommunaute[] = [];
	export let currentUserId: number | undefined = undefined;
	export let canRespond = true;
	/** Le texte d'invite du champ ; sans lui, « Votre réponse… », traduit au rendu. */
	export let placeholder: string | undefined = undefined;
	export let onSubmit: (contenu: string) => Promise<void> | void;
	export let onDelete: (repId: number) => Promise<void> | void;
	export let onReport: ((repId: number) => Promise<void> | void) | null = null;
	/** Proposer « Masquer ce que publie… » sur la réponse d'un autre résident (#2861) :
	 *  le geste vit dans `#lib/masquages` ; ses réponses quittent la liste aussitôt. */
	export let masquable = false;
	export let expanded = false;

	//  L'accordéon (30/09/2026) : ouvrir les réponses d'une idée replie celles
	//  d'une autre (`#lib/accordeon`). Le champ en cours de saisie n'est pas
	//  perdu — `content` vit dans le composant, seul l'affichage se replie.
	const accordeon = membre('reponses', () => (expanded = false));
	onDestroy(accordeon.liberer);
	let zone: HTMLElement;
	function basculerReponses() {
		expanded = !expanded;
		if (expanded) accordeon.prendre(zone);
	}

	const masquerAuteur = (id: number | null, nom: string) =>
		id && masquer(id, nom, () => (reponses = reponses.filter((r) => r.auteur_id !== id)));

	let content = '';
	let submitting = false;

	$: nb = reponses?.length ?? 0;

	async function submit() {
		const c = content.trim();
		if (!c) return;
		submitting = true;
		try {
			await onSubmit(c);
			content = '';
		} catch {
			/* le parent affiche l'erreur (toast) ; on conserve le texte saisi */
		} finally {
			submitting = false;
		}
	}

	//  La boîte de la charte, et non `confirm()` natif (#605) : une réponse
	//  supprimée ne revient pas, le rouge le dit.
	async function remove(id: number) {
		if (!(await confirmer(SUPPRESSION($t('Cette réponse'))))) return;
		await onDelete(id);
	}
</script>

<div class="reponses-zone" bind:this={zone}>
	<button
		type="button"
		class="reponses-toggle"
		on:click={basculerReponses}
		aria-expanded={expanded}
		aria-label={expanded ? $t('Masquer les réponses') : $t('Voir les réponses')}
	>
		💬 {nb > 0 ? $tn('{n} réponse', '{n} réponses', nb) : $t('Répondre')}
	</button>

	{#if expanded}
		<div class="reponses-liste">
			{#each reponses as rep (rep.id)}
				<div class="reponse" class:cs={rep.est_cs}>
					<div class="reponse-tete">
						<span class="reponse-auteur">{rep.auteur_nom}</span>
						{#if rep.auteur_batiment}<span class="badge badge-gray">
								{rep.auteur_batiment}
							</span>{/if}
						{#if rep.auteur_role}<span
								class="badge"
								class:badge-blue={rep.est_cs}
								class:badge-gray={!rep.est_cs}
							>
								{rep.auteur_role}
							</span>{/if}
						{#if rep.est_cs}<span class="reponse-poids" title={$t('Réponse du conseil syndical')}>
								⭐
							</span>{/if}
						<small class="reponse-date">{fmtDateShort(rep.cree_le)}</small>
						{#if onReport && rep.auteur_id !== currentUserId}
							<!--  Au trait, comme toutes les actions du site (10/10/2026) : le
							      pictogramme gris EST la discrétion que l'opacité réduite
							      donnait à l'émoji rouge. -->
							<button
								class="btn-icon reponse-signaler"
								title={$t('Signaler cette réponse au conseil syndical')}
								aria-label={$t('Signaler cette réponse')}
								on:click={() => onReport?.(rep.id)}
							>
								<IconeAction icone="flag" />
							</button>
						{/if}
						<!--  Le conseil ne se masque pas (`utils/masquage`) : le geste ne s'offre
						      pas sur sa réponse, et le serveur refuserait de toute façon. -->
						{#if masquable && rep.auteur_id && rep.auteur_id !== currentUserId && !rep.est_cs}
							<button
								class="btn-icon"
								title={$t('Masquer ce que publie {nom}', { nom: rep.auteur_nom })}
								aria-label={$t('Masquer ce que publie {nom}', { nom: rep.auteur_nom })}
								on:click={() => masquerAuteur(rep.auteur_id, rep.auteur_nom)}
							>
								<IconeAction icone="eye-off" />
							</button>
						{/if}
						<!--  `peut_supprimer` : la conclusion de `peut_commenter`, servie (#2506). -->
						{#if rep.peut_supprimer}
							<button
								class="btn-icon-danger reponse-suppr"
								title={$t('Supprimer cette réponse')}
								aria-label={$t('Supprimer cette réponse')}
								on:click={() => remove(rep.id)}
							>
								<IconeAction icone="trash-2" />
							</button>
						{/if}
					</div>
					<div class="reponse-contenu">{rep.contenu}</div>
				</div>
			{/each}

			{#if canRespond}
				<!--  Le champ vit dans un `.field` : c'est la définition unique du champ,
				      fond beige compris. Il recomposait sa peau à la main — bordure, rayon,
				      remplissage, taille — donc un fond BLANC au milieu d'un site beige.
				      Signalé à l'écran le 28/08/2026, sur la page d'un sondage.
				      ⚠️ `lint:styles` ne l'a pas vu : il refuse un sélecteur d'élément NU,
				      et `.reponse-form textarea` est qualifié. Angle mort suivi en #593. -->
				<div class="reponse-form">
					<div class="field champ-en-ligne">
						<textarea
							bind:value={content}
							rows="2"
							placeholder={placeholder ?? $t('Votre réponse…')}></textarea>
					</div>
					<button class="btn btn-primary" disabled={submitting} on:click={submit}>
						{submitting ? $t('Envoi…') : $t('Répondre')}
					</button>
				</div>
			{/if}
		</div>
	{/if}
</div>

<style>
	.reponses-zone {
		margin-top: 0.5rem;
		border-top: 1px solid var(--color-border);
		padding-top: 0.5rem;
	}
	.reponses-toggle {
		background: none;
		border: none;
		color: var(--color-primary);
		font-size: var(--fs-md);
		font-weight: 600;
		cursor: pointer;
		padding: 0.1rem 0;
	}
	@media (hover: hover) and (pointer: fine) {
		.reponses-toggle:hover {
			text-decoration: underline;
		}
	}
	.reponses-liste {
		margin-top: 0.5rem;
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}
	.reponse {
		border: 1px solid var(--color-border);
		border-left: 3px solid var(--color-border);
		border-radius: var(--radius);
		padding: 0.5rem 0.7rem;
		background: var(--color-surface);
	}
	.reponse.cs {
		border-left-color: var(--color-primary);
		background: var(--color-primary-light);
	}
	.reponse-tete {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.4rem;
		margin-bottom: 0.25rem;
	}
	.reponse-auteur {
		font-weight: 600;
		font-size: var(--fs-md);
	}
	.reponse-poids {
		font-size: var(--fs-sm);
	}
	.reponse-date {
		color: var(--color-text-muted);
		font-size: var(--fs-2xs);
	}
	.reponse-suppr {
		margin-left: auto;
	}
	.reponse-signaler {
		margin-left: auto;
	}
	/*  Signaler PUIS supprimer : la corbeille suit le drapeau, elle ne se pousse
	    pas une seconde fois à droite. */
	.reponse-signaler + .reponse-suppr {
		margin-left: 0;
	}
	.reponse-contenu {
		font-size: var(--fs-md);
		white-space: pre-wrap;
		word-break: break-word;
	}
	.reponse-form {
		display: flex;
		gap: 0.5rem;
		align-items: flex-start;
		margin-top: 0.3rem;
	}
	/*  La PEAU du champ vient de `.field textarea` (composants.css). Ne restent
	    ici que la disposition — largeur dans la rangée — et le redimensionnement,
	    qui sont propres à ce contexte et ne recomposent rien. */
	.reponse-form .field {
		flex: 1;
	}
	.reponse-form textarea {
		resize: vertical;
	}
</style>

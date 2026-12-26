<!--
  La démarche « Nouvel arrivant » du profil : le résident dit s'il emménage
  (interphone, boîte aux lettres…) ou s'il était déjà là. Elle ne s'affiche que
  tant qu'il n'a pas répondu.

  Extrait de `routes/(app)/profil/+page.svelte` le 29/09/2026 (#779,
  modularité) : état, gestes et rendu partent ensemble — la page ne s'en
  servait que pour décider d'afficher la section.
-->
<script lang="ts">
	import { auth as authApi, type ArriveeDeclaree, type User } from '#lib/api/index.ts';
	import { currentUser, setUser } from '#lib/stores/auth.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let batiments: { id: number; numero: string }[] = [];
	/** Ce que la personne a déjà dit de son arrivée (#4130) : rien ne se redemande. */
	export let arrivee: ArriveeDeclaree | null = null;

	let choix: '' | 'nouvel_arrivant' | 'deja_resident' = '';
	let batimentNumero = '';
	let ancienResident = '';
	let ancienResidentInconnu = false;
	let enregistrement = false;
	/** `null` : pas touché ; le nom déjà déclaré s'affiche et part. */
	let interphone: string | null = null;
	$: nomInterphone = interphone ?? arrivee?.nom_interphone ?? '';

	//  Même déclencheur que les champs du profil : le STORE, pas le montage — le
	//  layout `(app)` le peuple après les `onMount` des enfants.
	let initialise = false;
	$: if ($currentUser && !initialise) {
		initialise = true;
		initialiserDepuis($currentUser);
	}

	function initialiserDepuis(u: User) {
		batimentNumero = u.batiment_nom?.replace(/[^0-9]/g, '') ?? '';
		// Démarche arrivant : lire depuis la base (fallback localStorage pour migration)
		if (u.demarche_arrivant === 'nouvel_arrivant' || u.demarche_arrivant === 'deja_resident') {
			choix = u.demarche_arrivant;
			return;
		}
		const savedChoix = localStorage.getItem(`profil_arrivant_choix_${u.id}`);
		if (savedChoix === 'nouvel_arrivant' || savedChoix === 'deja_resident') {
			choix = savedChoix;
			// Migrer vers la base
			authApi
				.updateMe({ demarche_arrivant: savedChoix })
				.then((updated) => setUser(updated))
				.catch(() => {});
		}
	}

	async function declarerNouvelArrivant() {
		if (!ancienResidentInconnu && !ancienResident.trim()) {
			toast('error', $t("Indiquez l'ancien résident ou cochez 'Je ne sais pas'."));
			return;
		}
		enregistrement = true;
		await tenter(async () => {
			const batimentFinal = batimentNumero
				? `Bât. ${batimentNumero}`
				: ($currentUser?.batiment_nom || '').trim() || null;
			await authApi.declarerNouvelArrivant({
				batiment: batimentFinal,
				ancien_resident: ancienResidentInconnu ? null : ancienResident.trim() || null,
				ancien_resident_inconnu: ancienResidentInconnu,
				nom_interphone: interphone === null ? undefined : interphone.trim(),
			});
			choix = 'nouvel_arrivant';
			//  Le nom est parti avec la démarche : il ne reste que dans son dossier.
			if (arrivee) arrivee = { ...arrivee, nom_interphone: null };
			// Rafraîchir le user en store (la base a été mise à jour côté serveur)
			authApi
				.me()
				.then((u) => setUser(u))
				.catch(() => {});
		}, $t('Déclaration Nouvel Arrivant envoyée'));
		enregistrement = false;
	}

	async function declarerDejaResident() {
		await tenter(async () => {
			const updated = await authApi.updateMe({ demarche_arrivant: 'deja_resident' });
			setUser(updated);
			choix = 'deja_resident';
		}, $t('Choix enregistré : déjà résident (aucune démarche nouvel arrivant).'));
	}
</script>

{#if !choix}
	<section class="card demarche">
		<h2 class="section-title">{$t('Démarche Nouvel Arrivant')}</h2>
		<p class="aide consigne">
			{$t(
				"Ce choix vous appartient : vous êtes la meilleure personne pour savoir si vous venez d'arriver dans la résidence.",
			)}
		</p>
		<div class="explication">
			<EncartAvertissement>
				{$t('Vous venez de créer un compte sur la plateforme.')}
				<br />
				<PhraseBalisee
					phrase={$t(
						'{arrivant} : vous emménagez réellement dans la résidence (Démarches nouvel arrivant : interphone, BAL, ...)',
					)}
					gras={{ arrivant: $t('Nouvel arrivant') }}
				/>
				<br />
				<PhraseBalisee
					phrase={$t(
						'{resident} : vous venez de créer un compte mais vous étiez déjà résident (donc pas de démarche nouvel arrivant)',
					)}
					gras={{ resident: $t('Déjà résident') }}
				/>
			</EncartAvertissement>
		</div>

		<!--  Les bâtiments viennent de la copropriété. Un repli « Bât. 1 à 4 » écrit
		      en dur les remplaçait quand la liste manquait : c'étaient ceux de CETTE
		      résidence (29/09/2026). La page dit déjà, par son bandeau, que la liste
		      n'a pas pu être chargée. -->
		<div class="field">
			<label for="arr-bat">{$t('Bâtiment concerné')}</label>
			<select id="arr-bat" bind:value={batimentNumero}>
				<option value="">{$t('— Sélectionner —')}</option>
				{#each batiments as bat (bat.numero)}
					<option value={String(bat.numero)}>{$t('Bât. {numero}', { numero: bat.numero })}</option>
				{/each}
			</select>
		</div>
		<div class="field">
			<label for="arr-ancien">{$t("Nom de l'ancien résident")}</label>
			<input
				id="arr-ancien"
				type="text"
				bind:value={ancienResident}
				disabled={ancienResidentInconnu}
				placeholder={$t('Ex : Mme Dupont')}
			/>
		</div>
		<label class="case-inconnu">
			<input type="checkbox" bind:checked={ancienResidentInconnu} />
			{$t('Je ne sais pas')}
		</label>
		<div class="field">
			<label for="arr-interphone">{$t('Nom pour l’interphone et la boîte aux lettres')}</label>
			<input
				id="arr-interphone"
				type="text"
				maxlength="120"
				value={nomInterphone}
				on:input={(e) => (interphone = e.currentTarget.value)}
			/>
			<p class="aide">{$t('Seulement s’il diffère du nom du compte.')}</p>
		</div>
		<div class="form-actions">
			<button class="btn btn-primary" on:click={declarerNouvelArrivant} disabled={enregistrement}>
				{enregistrement ? $t('Envoi…') : $t('Je suis un nouvel arrivant')}
			</button>
			<button
				class="btn btn-arrivant-deja"
				type="button"
				on:click={declarerDejaResident}
				disabled={enregistrement}
			>
				{$t('Je suis déjà résident')}
			</button>
		</div>
	</section>
{/if}

<style>
	.demarche {
		margin-bottom: 1.5rem;
	}
	.consigne {
		margin-bottom: 0.6rem;
	}
	.explication {
		margin-bottom: 0.8rem;
	}
	.case-inconnu {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		margin-top: -0.35rem;
		margin-bottom: 0.7rem;
		font-size: var(--fs-base);
		color: var(--color-text-muted);
	}
	.btn-arrivant-deja {
		background: var(--color-success-plein);
		color: var(--color-sur-plein);
	}
	@media (hover: hover) and (pointer: fine) {
		.btn-arrivant-deja:hover:not(:disabled) {
			background: var(--color-success-plein-survol);
		}
	}
</style>

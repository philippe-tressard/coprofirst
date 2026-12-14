<!--
  Le CORPS d'une carte du registre (onglet « Installations », R4 #1880) : ce que la
  référence sait d'une installation, et ce que l'opérateur décide.

  Dans l'ordre du geste :
  0. **Alertes** — ce que la référence lui reproche (R4b #1960), avant tout le reste :
     c'est ce qui appelle la décision ; les graves partent aussi par courriel ;
  1. **Décision** — les gestes que le SERVEUR dit possibles (`gestes_possibles`) ;
     l'écran n'a pas de seconde table des transitions — « Supprimer » compris, offert
     à une installation résiliée seulement ;
  2. **Services accordés** — une case par service que la référence peut accorder ;
  2 bis. **Canal et version** — canal, vague, et la version cible qui en
     découle (`DistributionInstallation`, R5 #1881) ;
  3. **Administrateur d'installation** — le contact qu'il a déclaré ;
  4. **Dernier rapport nocturne** — des nombres et des coches de conformité
     (`CocheConformite` : conforme, à corriger, inconnu), rien d'un résident ;
  5. **Contrat accepté** — le texte EXACT archivé sous l'identifiant (D26) ;
  6. **Journal des décisions** — qui, quand, quoi, pourquoi.

  Un geste et un enregistrement de services demandent un MOTIF (`#lib/saisie`) :
  le journal dit pourquoi. Ils partent dans le bail au prochain renouvellement de
  l'installation — la référence ne pousse jamais (§4.11, règle 5), et l'écran le dit.
-->
<script lang="ts">
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { createEventDispatcher } from 'svelte';
	import CocheConformite from '#lib/components/CocheConformite.svelte';
	import DistributionInstallation from '#lib/components/DistributionInstallation.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import type {
		FicheInstallation,
		GesteRegistre,
		ServiceAccordable,
		VagueLue,
		VersionsPubliees,
	} from '#lib/api/index.ts';
	import { fmtDatetime } from '#lib/date.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import {
		COPIE_HORS_MACHINE,
		GESTES_REGISTRE,
		libelleDecision,
		pointsPosture,
		pointTraduit,
	} from '#lib/registre-installations.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import TexteMarkdown from '#lib/components/TexteMarkdown.svelte';

	export let fiche: FicheInstallation;
	export let accordables: ServiceAccordable[] = [];
	export let versions: VersionsPubliees = { proposees: [], lues_le: null };
	export let vagues: VagueLue[] = [];
	export let enCours = false;

	const dispatch = createEventDispatcher<{
		geste: GesteRegistre;
		services: string[];
	}>();

	/** Les cases, partant de ce que la référence accorde aujourd'hui. */
	let choisis: string[] = [];
	$: choisis = [...fiche.services_autorises];
	$: modifie =
		choisis.length !== fiche.services_autorises.length ||
		choisis.some((c) => !fiche.services_autorises.includes(c));

	$: gestes = fiche.gestes_possibles;
	$: r = fiche.dernier_rapport;

	function basculerService(code: string, coche: boolean) {
		choisis = coche ? [...choisis, code] : choisis.filter((c) => c !== code);
	}

	function mo(v: number | null): string {
		return v === null ? $t('inconnu') : $t('{n} Mo', { n: fmtNombre(v) });
	}
</script>

{#if fiche.alertes.length}
	<h4 class="intertitre">{$t('Alertes')}</h4>
	<EncartAvertissement role="status">
		<ul class="alertes">
			{#each fiche.alertes as a (a.code)}
				<li>
					<strong>{a.libelle}</strong>{SEPARATEUR.tiret}{a.message}
					{#if a.grave}<span class="badge badge-red">{$t('courriel à l’opérateur')}</span>{/if}
				</li>
			{/each}
		</ul>
	</EncartAvertissement>
{/if}

{#if gestes.length}
	<h4 class="intertitre">{$t('Décision')}</h4>
	<div class="gestes">
		{#each gestes as g (g)}
			<button
				type="button"
				class="btn"
				class:btn-primary={GESTES_REGISTRE[g].principal}
				class:btn-danger={GESTES_REGISTRE[g].definitif}
				disabled={enCours}
				title={$t(GESTES_REGISTRE[g].effet)}
				on:click={() => dispatch('geste', g)}
			>
				<Icon name={GESTES_REGISTRE[g].icone} size={15} />{$t(GESTES_REGISTRE[g].libelle)}
			</button>
		{/each}
	</div>
	<p class="aide">
		{$t('Un motif est demandé, et s’inscrit au journal.')}
		{#if gestes.includes('supprimer')}
			{$t(
				'Supprimer retire l’installation de la liste ; seul le contrat accepté reste archivé, cinq ans après la résiliation.',
			)}
		{:else}
			{$t(
				'La décision part dans le bail au prochain renouvellement de l’installation',
			)}{SEPARATEUR.tiret}{$t('chaque nuit, ou quand son administrateur le demande.')}
		{/if}
	</p>
{/if}

{#if fiche.services_modifiables}
	<h4 class="intertitre">{$t('Services accordés')}</h4>
	<div class="services">
		{#each accordables as s (s.code)}
			<label class="case">
				<input
					type="checkbox"
					checked={choisis.includes(s.code)}
					disabled={enCours}
					on:change={(e) => basculerService(s.code, e.currentTarget.checked)}
				/>
				{s.libelle}
			</label>
		{/each}
	</div>
	<p class="aide">
		{$t(
			'Une réplique n’allume que ce qui est coché ici, et seulement tant qu’elle est active. La vérification de la version reste toujours permise.',
		)}
	</p>
	{#if modifie}
		<PiedFormulaire
			soumission={false}
			{enCours}
			on:annule={() => (choisis = [...fiche.services_autorises])}
			on:enregistre={() => dispatch('services', choisis)}
		/>
	{/if}

	<DistributionInstallation {fiche} {versions} {vagues} {enCours} on:distribution />
{/if}

<h4 class="intertitre">{$t('Administrateur d’installation')}</h4>
{#if fiche.contact}
	<dl class="faits">
		<dt>{$t('Nom')}</dt>
		<dd>{fiche.administrateur}</dd>
		<dt>{$t('Courriel')}</dt>
		<dd><a href="mailto:{fiche.contact.courriel}">{fiche.contact.courriel}</a></dd>
		{#if fiche.contact.telephone}
			<dt>{$t('Téléphone')}</dt>
			<dd>{fiche.contact.telephone}</dd>
		{/if}
		<dt>{$t('Déclaré le')}</dt>
		<dd>{fmtDatetime(fiche.contact.mis_a_jour_le)}</dd>
	</dl>
{:else}
	<p class="aide">{$t('Aucun contact déclaré.')}</p>
{/if}

<h4 class="intertitre">{$t('Dernier rapport nocturne')}</h4>
{#if r && fiche.dernier_rapport_le}
	<dl class="faits">
		<dt>{$t('Reçu le')}</dt>
		<dd>{fmtDatetime(fiche.dernier_rapport_le)}</dd>
		<dt>{$t('Version')}</dt>
		<dd>
			{`v${r.identite.version_logicielle}`}{#if r.identite.derniere_mise_a_jour}{SEPARATEUR.point}{$t(
					'dernière mise à jour : {date}',
					{ date: r.identite.derniere_mise_a_jour },
				)}{/if}
		</dd>
		<dt>{$t('Hébergement')}</dt>
		<dd>
			{[r.hebergement.hebergeur, r.hebergement.pays_donnees, r.hebergement.architecture]
				.filter(Boolean)
				.join(SEPARATEUR.point) || $t('inconnu')}
		</dd>
		<dt>{$t('Disque')}</dt>
		<dd>
			{$t('{occupe} sur {total}', {
				occupe: mo(r.hebergement.disque_occupe_mo),
				total: mo(r.hebergement.disque_total_mo),
			})}
		</dd>
		<dt>{$t('Base')}</dt>
		<dd>
			{r.hebergement.moteur_base ?? $t('inconnu')}{SEPARATEUR.point}{mo(
				r.hebergement.taille_bases_mo,
			)}
		</dd>
		<dt>{$t('Sauvegarde')}</dt>
		<dd>
			<span class="conformites">
				<span>
					{r.sauvegarde.derniere_reussie_le
						? fmtDatetime(r.sauvegarde.derniere_reussie_le)
						: $t('aucune connue')}
				</span>
				<CocheConformite
					point={pointTraduit(COPIE_HORS_MACHINE, $t)}
					conforme={r.sauvegarde.copie_hors_machine}
				/>
			</span>
		</dd>
		<dt>{$t('Posture')}</dt>
		<dd>
			<ul class="conformites">
				{#each pointsPosture(r.posture, $t) as p (p.cle)}
					<li><CocheConformite point={p.point} conforme={p.conforme} /></li>
				{/each}
			</ul>
		</dd>
		<!--  Un compte inconnu (`null`, rendu « — ») garde la forme plurielle :
		      `Infinity` ne sert qu'au choix de la forme, la valeur dite reste « — ». -->
		{#each r.coproprietes as c (c.identifiant)}
			<dt>{$t('Copropriété')}</dt>
			<dd>
				{c.nom}{SEPARATEUR.point}{$tn('{n} lot', '{n} lots', c.lots ?? Infinity, {
					n: fmtNombre(c.lots),
				})}{SEPARATEUR.point}{$tn(
					'{n} utilisateur actif sur {total}',
					'{n} utilisateurs actifs sur {total}',
					c.utilisateurs_actifs ?? Infinity,
					{
						n: fmtNombre(c.utilisateurs_actifs),
						total: fmtNombre(c.utilisateurs_inscrits),
					},
				)}
			</dd>
		{/each}
	</dl>
{:else}
	<p class="aide">
		{$t('Aucun rapport reçu : il part chaque nuit, avec le renouvellement du bail.')}
	</p>
{/if}

<h4 class="intertitre">{$t('Contrat accepté')}</h4>
{#each fiche.contrats as c (c.version)}
	<p class="contrat">
		{$t('Version {version}, acceptée le {date} par {nom}', {
			version: c.version,
			date: fmtDatetime(c.accepte_le),
			nom: c.accepte_par,
		})}
		<span class="aide">
			{SEPARATEUR.tiret}<PhraseBalisee
				phrase={$t('empreinte {valeur}')}
				code={{ valeur: c.empreinte.slice(0, 16) }}
			/>
		</span>
	</p>
	<details>
		<summary>{$t('Lire le texte archivé')}</summary>
		<!--  Le texte ARCHIVÉ tel qu'il a été accepté : juridique, il reste en français
		      (#3303) ; seul son nom accessible suit la langue. -->
		<div lang="fr">
			<TexteMarkdown
				texte={c.texte}
				libelle={$t('Texte archivé des conditions, version {version}', { version: c.version })}
			/>
		</div>
	</details>
{:else}
	<p class="aide">{$t('Aucun contrat archivé.')}</p>
{/each}

<h4 class="intertitre">{$t('Journal des décisions')}</h4>
<ol class="journal">
	{#each fiche.decisions as d, n (n)}
		<li>
			<span class="quand">{fmtDatetime(d.cree_le)}</span>
			<strong>{libelleDecision(d.geste, $t)}</strong>{#if d.motif}{SEPARATEUR.tiret}{d.motif}{/if}
			<span class="auteur">{SEPARATEUR.point}{d.auteur}</span>
		</li>
	{:else}
		<li class="aide">{$t('Aucune décision.')}</li>
	{/each}
</ol>

<style>
	.intertitre:first-child {
		margin-top: 0.25rem;
	}
	.gestes,
	.services {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem 1rem;
		align-items: center;
	}
	.gestes .btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
	}
	.alertes {
		margin: 0;
		padding-left: 1.1rem;
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}
	.faits {
		display: grid;
		grid-template-columns: max-content 1fr;
		gap: 0.25rem 0.75rem;
		margin: 0;
		font-size: var(--fs-sm);
	}
	.faits dt {
		color: var(--color-text-muted);
	}
	.faits dd {
		margin: 0;
		overflow-wrap: anywhere;
	}
	/*  Les points de conformité se suivent et passent à la ligne entiers : une
	    coche ne se sépare jamais de son fait. */
	.conformites {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.3rem 1rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	.contrat {
		margin: 0 0 0.3rem;
		font-size: var(--fs-sm);
	}
	.journal {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		font-size: var(--fs-sm);
	}
	.auteur {
		color: var(--color-text-muted);
	}
	.quand {
		color: var(--color-text-muted);
		margin-right: 0.4rem;
		font-variant-numeric: tabular-nums;
	}
	@media (max-width: 480px) {
		.faits {
			grid-template-columns: 1fr;
		}
		.faits dd {
			margin-bottom: 0.3rem;
		}
	}
</style>

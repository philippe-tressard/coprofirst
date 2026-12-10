import { chargerCatalogue } from '#lib/i18n/index.ts';

/**
 * Le catalogue de la langue servie (#3299), joint aux données du layout racine — sur le
 * serveur comme dans le navigateur, avant le premier rendu : la page s'hydrate dans la
 * langue où elle a été rendue. Le français n'en a pas ; sans langue servie (`null`), la
 * page part en français et le layout la relit au montage.
 */
export const load = async ({ data }) => ({
	...data,
	catalogue: data.langue ? await chargerCatalogue(data.langue) : null,
});

/**
 * Every `src/features/<name>/routes.tsx` exports `featureRoutes`; they are collected here, so
 * adding a feature never edits a shared route or navigation list.
 */
import type { ReactNode } from 'react';
import type { Role } from '../auth/types';

export interface FeatureRoute {
  path: string;
  element: ReactNode;
  /** Only these roles may open the route (others see "no access"). Omit for any signed-in user. */
  roles?: Role[];
  /** Adds a navigation link; lower `order` comes first. */
  nav?: { label: string; order: number };
}

export interface NavItem {
  path: string;
  label: string;
  order: number;
}

interface FeatureModule {
  featureRoutes: FeatureRoute[];
}

const modules = import.meta.glob<FeatureModule>('./*/routes.tsx', { eager: true });

export const featureRoutes: FeatureRoute[] = Object.keys(modules)
  .sort()
  .flatMap((key) => modules[key]?.featureRoutes ?? []);

/** Navigation links the given role may see, sorted by `order`. */
export function navItemsFor(
  role: Role,
  routes: readonly FeatureRoute[] = featureRoutes,
): NavItem[] {
  return routes
    .flatMap((route) =>
      route.nav && (!route.roles || route.roles.includes(role))
        ? [{ path: route.path, label: route.nav.label, order: route.nav.order }]
        : [],
    )
    .sort((a, b) => a.order - b.order || a.label.localeCompare(b.label));
}

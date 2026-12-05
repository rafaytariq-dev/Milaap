import { lazy } from 'react';
import type { FeatureRoute } from '../registry';

const CasePage = lazy(() => import('./CasePage').then((m) => ({ default: m.CasePage })));
const CasesPage = lazy(() => import('./CasesPage').then((m) => ({ default: m.CasesPage })));
const NewCasePage = lazy(() => import('./NewCasePage').then((m) => ({ default: m.NewCasePage })));

export const featureRoutes: FeatureRoute[] = [
  { path: '/cases', element: <CasesPage />, nav: { label: 'Cases', order: 20 } },
  { path: '/cases/new', element: <NewCasePage /> },
  { path: '/cases/:id', element: <CasePage /> },
];

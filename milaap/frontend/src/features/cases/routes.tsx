import type { FeatureRoute } from '../registry';
import { CasePage } from './CasePage';
import { CasesPage } from './CasesPage';
import { NewCasePage } from './NewCasePage';
export const featureRoutes: FeatureRoute[] = [
  { path: '/cases', element: <CasesPage />, nav: { label: 'Cases', order: 20 } },
  { path: '/cases/new', element: <NewCasePage /> },
  { path: '/cases/:id', element: <CasePage /> },
];

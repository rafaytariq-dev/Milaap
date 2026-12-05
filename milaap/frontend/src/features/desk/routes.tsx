import { lazy } from 'react';
import type { FeatureRoute } from '../registry';

const DeskPage = lazy(() => import('./DeskPage').then((m) => ({ default: m.DeskPage })));

export const featureRoutes: FeatureRoute[] = [
  { path: '/', element: <DeskPage />, nav: { label: 'Desk', order: 10 } },
];

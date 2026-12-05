import { lazy } from 'react';
import type { FeatureRoute } from '../registry';

const FoundDetailPage = lazy(() =>
  import('./FoundDetailPage').then((m) => ({ default: m.FoundDetailPage })),
);
const FoundListPage = lazy(() =>
  import('./FoundListPage').then((m) => ({ default: m.FoundListPage })),
);
const RegisterFoundPage = lazy(() =>
  import('./RegisterFoundPage').then((m) => ({ default: m.RegisterFoundPage })),
);

export const featureRoutes: FeatureRoute[] = [
  {
    path: '/found',
    element: <FoundListPage />,
    roles: ['admin', 'coordinator', 'volunteer'],
    nav: { label: 'Found people', order: 30 },
  },
  {
    path: '/found/new',
    element: <RegisterFoundPage />,
    roles: ['admin', 'coordinator', 'volunteer'],
  },
  {
    path: '/found/:id',
    element: <FoundDetailPage />,
    roles: ['admin', 'coordinator', 'volunteer'],
  },
];

import { lazy } from 'react';
import type { FeatureRoute } from '../registry';

const ApprovalsPage = lazy(() =>
  import('./ApprovalsPage').then((m) => ({ default: m.ApprovalsPage })),
);
const MatchCardPage = lazy(() =>
  import('./MatchCardPage').then((m) => ({ default: m.MatchCardPage })),
);

export const featureRoutes: FeatureRoute[] = [
  {
    path: '/approvals',
    element: <ApprovalsPage />,
    roles: ['admin', 'coordinator'],
    nav: { label: 'Approvals', order: 15 },
  },
  {
    path: '/matches/:id',
    element: <MatchCardPage />,
    roles: ['admin', 'coordinator'],
  },
];

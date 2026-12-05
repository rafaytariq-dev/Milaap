import type { FeatureRoute } from '../registry';
import { ApprovalsPage } from './ApprovalsPage';
import { MatchCardPage } from './MatchCardPage';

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

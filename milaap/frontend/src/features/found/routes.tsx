import type { FeatureRoute } from '../registry';
import { FoundDetailPage } from './FoundDetailPage';
import { FoundListPage } from './FoundListPage';
import { RegisterFoundPage } from './RegisterFoundPage';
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

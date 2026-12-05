import { lazy } from 'react';
import type { FeatureRoute } from '../registry';

const AdminPage = lazy(() => import('./AdminPage').then((m) => ({ default: m.AdminPage })));

export const featureRoutes: FeatureRoute[] = [
  {
    path: '/admin',
    element: <AdminPage />,
    roles: ['admin'],
    nav: { label: 'Admin', order: 90 },
  },
];
